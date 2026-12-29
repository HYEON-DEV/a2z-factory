#!/usr/bin/env python3
"""intake 슬롯의 계약 검사.

기능 스펙 머리에 작업 줄 다섯 개가 있어야 한다.

    이슈: #12 (<주소>)        또는  이슈: 없음 (로컬 요청)
    종류: 기능 | 결함 | 개선 | 잡일
    단계: spec, architect, build, verify, ship (design 건너뜀: <이유>)
    위험: 없음                 또는  위험: <무엇이 왜 위험한가>
    상태: 초안

그리고 작업이 연결돼 있어야 한다.
- 스펙이 있는 worktree 의 브랜치가 기본 브랜치가 아니다
- 이슈가 있으면 브랜치 이름에 이슈 번호가 들어 있다
- 목차 docs/spec.md 가 있으면 이 기능 스펙 링크가 있다 (없으면 첫 기능이라 spec 단계가 만든다)

종료 코드: 0 완료, 1 미완, 2 형식 오류

사용: python3 scripts/check-intake.py <기능 스펙> [--repo <worktree 루트>]
"""
import argparse
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mdlib import issue_number  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
KINDS = ("기능", "결함", "개선", "잡일")
ORDER = ("spec", "design", "architect", "build", "verify", "ship")
REQUIRED = ("spec", "build", "verify", "ship")
HEAD = ("이슈", "종류", "단계", "위험", "상태")
SKIP = re.compile(r"([a-z]+)\s*건너뜀\s*:\s*([^;)]*)")


def header(text):
    out = {}
    for line in text.splitlines():
        if line.startswith("## "):
            break
        m = re.match(r"^(이슈|종류|단계|위험|상태)\s*:\s*(.*)$", line.strip())
        if m and m.group(1) not in out:
            out[m.group(1)] = m.group(2).strip()
    return out


def parse_stages(value):
    """'spec, build (design 건너뜀: 이유; architect 건너뜀: 이유)' → (단계 목록, {건너뛴 단계: 이유})."""
    main, _, rest = value.partition("(")
    stages = [s.strip() for s in main.split(",") if s.strip()]
    skips = {m.group(1): m.group(2).strip() for m in SKIP.finditer(rest)}
    return stages, skips


def check_spec(text):
    h = header(text)
    errors, pending = [], []
    for key in HEAD:
        if key not in h:
            errors.append(f"머리에 '{key}:' 줄이 없음")
    if errors:
        return INVALID, errors

    if not (re.match(r"^#\d+\b", h["이슈"]) or h["이슈"] == "없음 (로컬 요청)"):
        errors.append(f"이슈 값은 '#<번호> (<주소>)' 또는 '없음 (로컬 요청)': {h['이슈']}")
    if h["종류"] not in KINDS:
        errors.append(f"종류 값은 {' / '.join(KINDS)}: {h['종류']}")
    if not h["위험"]:
        errors.append("위험 값이 비어 있음. 없으면 '없음'")

    stages, skips = parse_stages(h["단계"])
    unknown = [s for s in stages if s not in ORDER]
    if unknown:
        errors.append(f"모르는 단계: {', '.join(unknown)}")
    elif stages != sorted(stages, key=ORDER.index) or len(set(stages)) != len(stages):
        errors.append(f"단계 순서는 {', '.join(ORDER)}: {h['단계']}")
    if errors:
        return INVALID, errors

    for s in REQUIRED:
        if s not in stages:
            pending.append(f"'{s}' 단계는 건너뛸 수 없음")
    for s in ORDER:
        if s in stages or s in REQUIRED:
            continue
        if not skips.get(s):
            pending.append(f"'{s}' 를 건너뛴 이유가 없음: '({s} 건너뜀: <이유>)'")
        elif s == "architect" and h["종류"] != "잡일":
            pending.append("architect 는 종류가 잡일일 때만 건너뛸 수 있음")
    return (INCOMPLETE, pending) if pending else (DONE, [])


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def default_branch(repo):
    ref = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    return ref.split("/", 1)[1] if ref and "/" in ref else None


def check_link(repo, spec_path, branch, default, number):
    pending = []
    if branch is None or branch == "HEAD":
        pending.append("브랜치를 알 수 없음: git worktree 안에서 실행해야 함")
    elif branch in {default, "main", "master"}:
        pending.append(f"기본 브랜치({branch})에 있음: intake 가 만든 작업 브랜치의 worktree 에서 해야 함")
    elif number is not None and not re.search(rf"(?<!\d){number}(?!\d)", branch):
        pending.append(f"브랜치 이름에 이슈 번호 {number} 가 없음: {branch}")
    index = repo / "docs" / "spec.md"
    link = f"spec/{spec_path.name}"
    # 목차가 아직 없으면 첫 기능이다. spec 단계가 서비스 인터뷰로 목차를 만들며 링크를 넣는다.
    if index.is_file() and link not in index.read_text(encoding="utf-8"):
        pending.append(f"목차 docs/spec.md 에 '{link}' 링크가 없음")
    return pending


def main(argv):
    ap = argparse.ArgumentParser(description="intake 슬롯 계약 검사")
    ap.add_argument("spec")
    ap.add_argument("--repo")
    a = ap.parse_args(argv)
    spec_path = pathlib.Path(a.spec)
    if not spec_path.is_file():
        print(f"형식 오류\n- 기능 스펙이 없음: {spec_path}")
        return INVALID
    text = spec_path.read_text(encoding="utf-8")
    repo = pathlib.Path(a.repo) if a.repo else spec_path.resolve().parent.parent.parent
    code, msgs = check_spec(text)
    if code != INVALID:
        branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
        link = check_link(repo, spec_path, branch, default_branch(repo), issue_number(text))
        if link:
            code, msgs = INCOMPLETE, msgs + link
    print({DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}[code])
    for m in msgs:
        print("- " + m)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
