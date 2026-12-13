#!/usr/bin/env python3
"""ship 슬롯의 계약 검사.

PR 단계: 증거 폴더의 pr-body.md 에 "## 출시 판단" 절이 있고, 보안 점검 줄과 세 칸
(### 출시 중단 / ### 조건부 출시 / ### 출시 후 개선)이 모두 채워져 있어야 한다. 출시 중단이 "- 없음"이 아니면 미완이다.
배포 단계(--runbook): docs/runbook.md 에 "## 배포", "## 배포 후 확인", "## 롤백" 절이 있고 각 절에 명령이 있어야 한다.

PR이 병합됐는지와 배포가 성공했는지는 이 스크립트가 아니라 절차에서 gh 와 확인 명령으로 본다.

종료 코드: 0 완료, 1 미완(출시 중단 항목 있음), 2 형식 오류

사용: python3 scripts/check-ship.py <기능 스펙> [--evidence <폴더>] [--runbook]
"""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mdlib import section  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
BUCKETS = ("출시 중단", "조건부 출시", "출시 후 개선")
RUNBOOK_SECTIONS = ("배포", "배포 후 확인", "롤백")


def items(lines):
    return [l.strip()[1:].strip() for l in lines if l.strip().startswith("-") and l.strip()[1:].strip()]


def check_pr(text):
    lines = text.splitlines()
    judge = section(lines, "출시 판단", 2)
    if judge is None:
        return INVALID, ["pr-body.md 에 '## 출시 판단' 절이 없음"]
    errors, pending = [], []
    if not any(re.match(r"^-\s*보안 점검\s*(\(|:)", l.strip()) for l in judge):
        errors.append("출시 판단에 '- 보안 점검(<모델>): …' 줄이 없음")
    for b in BUCKETS:
        body = section(judge, b, 3)
        if body is None:
            errors.append(f"'### {b}' 칸이 없음")
            continue
        got = items(body)
        if not got:
            errors.append(f"'### {b}' 칸이 비어 있음. 없으면 '- 없음'")
        elif b == "출시 중단" and got != ["없음"]:
            pending += [f"출시 중단: {g}" for g in got if g != "없음"]
    if errors:
        return INVALID, errors
    if pending:
        return INCOMPLETE, pending
    return DONE, []


def check_runbook(text):
    if text is None:
        return INVALID, ["docs/runbook.md 가 없음"]
    lines = text.splitlines()
    errors = []
    for name in RUNBOOK_SECTIONS:
        body = section(lines, name, 2)
        if body is None:
            errors.append(f"runbook 에 '## {name}' 절이 없음")
            continue
        joined = "\n".join(body)
        code = re.findall(r"```[^\n]*\n(.*?)```", joined, re.S)
        inline = re.findall(r"`([^`\n]+)`", joined)
        if not any(c.strip() for c in code) and not inline:
            errors.append(f"runbook '## {name}' 절에 실행할 명령(코드 블록이나 `명령`)이 없음")
    return (INVALID, errors) if errors else (DONE, [])


def main(argv):
    ap = argparse.ArgumentParser(description="ship 슬롯 계약 검사")
    ap.add_argument("spec")
    ap.add_argument("--evidence")
    ap.add_argument("--runbook", action="store_true", help="배포 단계: docs/runbook.md 도 검사")
    a = ap.parse_args(argv)
    spec_path = pathlib.Path(a.spec)
    repo = spec_path.resolve().parent.parent.parent
    ev = pathlib.Path(a.evidence) if a.evidence else repo / ".a2z" / "tmp" / "evidence" / spec_path.stem
    body = ev / "pr-body.md"
    if not body.is_file():
        print(f"형식 오류\n- PR 본문 초안이 없음: {body}")
        return INVALID
    code, msgs = check_pr(body.read_text(encoding="utf-8"))
    if a.runbook:
        rb = repo / "docs" / "runbook.md"
        c2, m2 = check_runbook(rb.read_text(encoding="utf-8") if rb.is_file() else None)
        code, msgs = max(code, c2), msgs + m2
    print({DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}[code])
    for m in msgs:
        print("- " + m)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
