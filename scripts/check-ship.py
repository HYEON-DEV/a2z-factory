#!/usr/bin/env python3
"""ship 슬롯의 계약 검사.

증거 폴더의 pr-body.md 에 "## 출시 판단" 절이 있고, 보안 점검 줄과 세 칸
(### 출시 중단 / ### 조건부 출시 / ### 출시 후 개선)이 모두 채워져 있어야 한다. 출시 중단이 "- 없음"이 아니면 미완이다.
기능 스펙 머리에 "이슈: #<번호>" 가 있으면 PR 본문에 "Closes #<번호>" 줄이 있어야 한다(병합하면 이슈가 닫힌다).
배포는 deploy 슬롯의 일이다(scripts/check-deploy.py).

종료 코드: 0 완료, 1 미완(출시 중단 항목 있음), 2 형식 오류

사용: python3 scripts/check-ship.py <기능 스펙> [--evidence <폴더>]
"""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mdlib import issue_number, section  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
BUCKETS = ("출시 중단", "조건부 출시", "출시 후 개선")


def items(lines):
    return [l.strip()[1:].strip() for l in lines if l.strip().startswith("-") and l.strip()[1:].strip()]


def check_pr(text, issue=None):
    lines = text.splitlines()
    errors, pending = [], []
    if issue is not None and not re.search(rf"^(Closes|Fixes|Resolves) #{issue}\b", text, re.M | re.I):
        errors.append(f"PR 본문에 'Closes #{issue}' 줄이 없음 (기능 스펙의 이슈)")
    judge = section(lines, "출시 판단", 2)
    if judge is None:
        return INVALID, errors + ["pr-body.md 에 '## 출시 판단' 절이 없음"]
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


def main(argv):
    ap = argparse.ArgumentParser(description="ship 슬롯 계약 검사")
    ap.add_argument("spec")
    ap.add_argument("--evidence")
    a = ap.parse_args(argv)
    spec_path = pathlib.Path(a.spec)
    repo = spec_path.resolve().parent.parent.parent
    ev = pathlib.Path(a.evidence) if a.evidence else repo / ".a2z" / "tmp" / "evidence" / spec_path.stem
    body = ev / "pr-body.md"
    if not body.is_file():
        print(f"형식 오류\n- PR 본문 초안이 없음: {body}")
        return INVALID
    issue = issue_number(spec_path.read_text(encoding="utf-8")) if spec_path.is_file() else None
    code, msgs = check_pr(body.read_text(encoding="utf-8"), issue)
    print({DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}[code])
    for m in msgs:
        print("- " + m)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
