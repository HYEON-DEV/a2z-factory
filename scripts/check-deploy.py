#!/usr/bin/env python3
"""deploy 슬롯의 계약 검사.

1. 배포 방식이 정해졌나: 서비스 저장소 .a2z/cartridges.yml 에 "deploy: <카트리지>" 줄이 있어야 한다.
   "deploy: none" 이면 배포하지 않기로 정한 것이라 완료다.
2. docs/runbook.md 에 "## 배포", "## 배포 후 확인", "## 롤백", "## 관측" 절이 있고 각 절에 명령이 있어야 한다.
   "관측" 절은 "- <소스>: `<명령>`" 줄이 하나 이상 있어야 한다. operate 가 이 줄들을 돌린다.

배포와 배포 후 확인이 실제로 성공했는지는 절차에서 명령을 돌려 본다.

종료 코드: 0 완료, 2 형식 오류

사용: python3 scripts/check-deploy.py [--repo <서비스 저장소>]
"""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mdlib import section  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
SECTIONS = ("배포", "배포 후 확인", "롤백", "관측")
SOURCE = re.compile(r"^-\s*([^:`]+?)\s*:\s*`([^`]+)`")


def has_command(lines):
    joined = "\n".join(lines)
    code = re.findall(r"```[^\n]*\n(.*?)```", joined, re.S)
    return any(c.strip() for c in code) or bool(re.search(r"`[^`\n]+`", joined))


def observe_sources(text):
    body = section(text.splitlines(), "관측", 2) or []
    return [(m.group(1).strip(), m.group(2).strip()) for m in (SOURCE.match(l.strip()) for l in body) if m]


def check_runbook(text):
    if text is None:
        return INVALID, ["docs/runbook.md 가 없음"]
    lines = text.splitlines()
    errors = []
    for name in SECTIONS:
        body = section(lines, name, 2)
        if body is None:
            errors.append(f"runbook 에 '## {name}' 절이 없음")
        elif not has_command(body):
            errors.append(f"runbook '## {name}' 절에 실행할 명령(코드 블록이나 `명령`)이 없음")
    if section(lines, "관측", 2) is not None and not observe_sources(text):
        errors.append("runbook '## 관측' 절에 '- <소스>: `<명령>`' 줄이 없음")
    return (INVALID, errors) if errors else (DONE, [])


def deploy_choice(repo):
    cfg = pathlib.Path(repo) / ".a2z" / "cartridges.yml"
    if not cfg.is_file():
        return None
    for raw in cfg.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*deploy\s*:\s*([A-Za-z0-9._-]+)", raw.split("#", 1)[0])
        if m:
            return m.group(1)
    return None


def main(argv):
    ap = argparse.ArgumentParser(description="deploy 슬롯 계약 검사")
    ap.add_argument("--repo", default=".")
    a = ap.parse_args(argv)
    repo = pathlib.Path(a.repo)
    choice = deploy_choice(repo)
    if choice is None:
        print("형식 오류\n- 배포 방식이 정해지지 않음: .a2z/cartridges.yml 에 'deploy: <카트리지>' 줄이 없음")
        return INVALID
    if choice == "none":
        print("완료\n- 배포하지 않기로 정함 (deploy: none)")
        return DONE
    rb = repo / "docs" / "runbook.md"
    code, msgs = check_runbook(rb.read_text(encoding="utf-8") if rb.is_file() else None)
    print({DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}[code])
    for m in msgs:
        print("- " + m)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
