#!/usr/bin/env python3
"""build 슬롯의 계약 검사.

1. 기대값 추적: 기능 스펙 기대값 표의 번호(E1, E2…)가 모두 테스트 파일 어딘가에 적혀 있어야 한다.
2. 테스트 실행: 서비스 CLAUDE.md "명령" 절의 "- 테스트: <명령>"을 저장소 루트에서 실행해 종료 코드 0이어야 한다.
3. 테스트 약화 감시: 기준(--base, build 시작 시점의 커밋) 이후
   - 테스트 파일이 지워짐
   - 파일마다 건너뛰기 표시(@Disabled, skip, xit, .only 등) 개수가 늘어남
   - 기준에 있던 기대값 번호가 모든 테스트 파일에서 사라짐
   가운데 하나라도 있으면 형식 오류다.

종료 코드: 0 완료, 1 미완(추적 누락·테스트 실패), 2 형식 오류(명령 없음·테스트 약화)

사용: python3 scripts/check-build.py <기능 스펙> --base <커밋|EMPTY> [--repo <서비스 저장소>]
     저장소에 커밋이 없으면 --base EMPTY
"""
import argparse
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mdlib import section, table_rows  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
SKIP_DIRS = {".git", "node_modules", "build", "target", "dist", ".gradle", ".venv", "venv", "__pycache__", ".a2z"}
TEST_NAME = re.compile(
    r"(^|/)(test_[^/]+\.py|[^/]+_test\.(py|go)|[^/]+Tests?\.(java|kt)|[^/]+\.(test|spec)\.(js|jsx|ts|tsx|mjs))$")
TEST_DIR = re.compile(r"(^|/)(src/test|tests?|__tests__)/")
SKIP_MARK = re.compile(
    r"@Disabled\b|@Ignore\b|@unittest\.skip|pytest\.mark\.(skip|xfail)|\bx(it|describe|test)\(|"
    r"\b(it|describe|test)\.(skip|only|todo)\(|\bt\.Skip(Now|f)?\(")
E_MARK = re.compile(r"(?<![A-Za-z0-9])E(\d+)(?![A-Za-z0-9])")


def is_test_file(path):
    p = str(path).replace("\\", "/")
    if any(part in SKIP_DIRS for part in p.split("/")):
        return False
    return bool(TEST_NAME.search(p)) or (bool(TEST_DIR.search(p)) and p.endswith((".py", ".java", ".kt", ".js", ".ts", ".go")))


def count_skips(text):
    return len(SKIP_MARK.findall(text))


def markers(text):
    return {f"E{n}" for n in E_MARK.findall(text)}


def expectation_ids(spec_text):
    rows = table_rows(section(spec_text.splitlines(), "기대값", 2) or [])
    return [r[0] for r in rows if r and re.fullmatch(r"E\d+", r[0])]


def test_command(repo):
    md = repo / "CLAUDE.md"
    if not md.is_file():
        return None
    for line in md.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^-\s*테스트:\s*(.+)$", line.strip())
        if m:
            return m.group(1).strip().strip("`")
    return None


def current_tests(repo):
    out = {}
    for p in repo.rglob("*"):
        rel = p.relative_to(repo).as_posix()
        if p.is_file() and is_test_file(rel):
            out[rel] = p.read_text(encoding="utf-8", errors="replace")
    return out


def base_tests(repo, base):
    if base == EMPTY_TREE:
        return {}
    names = subprocess.run(["git", "ls-tree", "-r", "--name-only", base], cwd=repo,
                           capture_output=True, text=True, check=True).stdout.splitlines()
    out = {}
    for n in names:
        if is_test_file(n):
            out[n] = subprocess.run(["git", "show", f"{base}:{n}"], cwd=repo,
                                    capture_output=True, text=True).stdout
    return out


def check(spec_path, repo, base, run=True):
    repo = pathlib.Path(repo)
    errors, pending = [], []
    now = current_tests(repo)
    try:
        before = base_tests(repo, base)
    except subprocess.CalledProcessError:
        return INVALID, [f"기준 커밋을 읽을 수 없음: {base}"]

    for name, text in before.items():
        if name not in now:
            errors.append(f"기준 이후 테스트 파일이 지워짐: {name}")
        elif count_skips(now[name]) > count_skips(text):
            errors.append(f"기준 이후 건너뛰기 표시가 늘어남: {name}")
    for name, text in now.items():
        if name not in before and count_skips(text):
            errors.append(f"새 테스트 파일에 건너뛰기 표시가 있음: {name}")
    now_marks = set().union(*[markers(t) for t in now.values()]) if now else set()
    before_marks = set().union(*[markers(t) for t in before.values()]) if before else set()
    for m in sorted(before_marks - now_marks, key=lambda x: int(x[1:])):
        errors.append(f"기준에 있던 기대값 번호가 테스트에서 사라짐: {m}")

    cmd = test_command(repo)
    if cmd is None:
        errors.append("CLAUDE.md '명령' 절에 '- 테스트: <명령>' 줄이 없음")

    ids = expectation_ids(pathlib.Path(spec_path).read_text(encoding="utf-8"))
    if not ids:
        errors.append("기능 스펙에 기대값 번호(E1…)가 없음")
    for e in ids:
        if e not in now_marks:
            pending.append(f"{e} 를 확인하는 테스트가 없음 (테스트에 '{e}' 표시)")

    if errors:
        return INVALID, errors
    if run and cmd:
        r = subprocess.run(cmd, shell=True, cwd=repo, capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            tail = (r.stdout + r.stderr).strip().splitlines()[-5:]
            pending.append(f"테스트 실패 (종료 코드 {r.returncode}): " + " / ".join(tail))
    if pending:
        return INCOMPLETE, pending
    return DONE, []


def main(argv):
    ap = argparse.ArgumentParser(description="build 슬롯 계약 검사")
    ap.add_argument("spec")
    ap.add_argument("--base", required=True, help="build 시작 시점의 커밋. 커밋이 없으면 EMPTY")
    ap.add_argument("--repo", default=".")
    a = ap.parse_args(argv)
    base = EMPTY_TREE if a.base == "EMPTY" else a.base
    spec_path = pathlib.Path(a.repo) / a.spec if not pathlib.Path(a.spec).is_absolute() else pathlib.Path(a.spec)
    if not spec_path.is_file():
        print(f"형식 오류\n- 파일이 없음: {spec_path}")
        return INVALID
    code, msgs = check(spec_path, a.repo, base)
    print({DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}[code])
    for m in msgs:
        print("- " + m)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
