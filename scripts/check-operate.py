#!/usr/bin/env python3
"""operate 슬롯의 계약 검사.

docs/runbook.md 의 operate 절과 서비스 CLAUDE.md 의 로깅 규칙을 본다.
- "## 관측": "- <소스>: `<명령>`" 줄이 하나 이상
- "## 알림": "- 방식: <어디로 어떻게>" 줄
- "## 장애 대응": 실행할 명령이 하나 이상
- "## 백업·복구": 실행할 명령과 "- 마지막 복구 연습: YYYY-MM-DD, 결과: 성공|실패" 줄.
  실패했거나 90일이 지났으면 미완이다(복구할 수 있는지 모르는 상태).
- CLAUDE.md "## 로깅" 절이 비어 있지 않음

서비스의 .a2z/cartridges.yml 이 "deploy: none" 이면 운영할 서비스가 없으므로 완료다.

종료 코드: 0 완료, 1 미완(복구 연습 실패·오래됨), 2 형식 오류

사용: python3 scripts/check-operate.py [--repo <서비스 저장소>]
"""
import argparse
import datetime
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mdlib import section  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
DRILL = re.compile(r"^-\s*마지막 복구 연습:\s*(\d{4}-\d{2}-\d{2})\s*,\s*결과:\s*(성공|실패)")
SOURCE = re.compile(r"^-\s*([^:`]+?)\s*:\s*`([^`]+)`")
MAX_DRILL_AGE = 90


def has_command(lines):
    joined = "\n".join(lines)
    return any(c.strip() for c in re.findall(r"```[^\n]*\n(.*?)```", joined, re.S)) or bool(re.search(r"`[^`\n]+`", joined))


def check(runbook_text, claude_text, today=None):
    today = today or datetime.date.today()
    if runbook_text is None:
        return INVALID, ["docs/runbook.md 가 없음"]
    lines = runbook_text.splitlines()
    errors, pending = [], []

    observe = section(lines, "관측", 2)
    if observe is None or not any(SOURCE.match(l.strip()) for l in observe):
        errors.append("runbook '## 관측' 절에 '- <소스>: `<명령>`' 줄이 없음 (deploy 카트리지가 채운다)")

    alert = section(lines, "알림", 2)
    if alert is None:
        errors.append("runbook 에 '## 알림' 절이 없음")
    elif not any(re.match(r"^-\s*방식:\s*\S", l.strip()) for l in alert):
        errors.append("runbook '## 알림' 절에 '- 방식: <어디로 어떻게>' 줄이 없음")

    incident = section(lines, "장애 대응", 2)
    if incident is None:
        errors.append("runbook 에 '## 장애 대응' 절이 없음")
    elif not has_command(incident):
        errors.append("runbook '## 장애 대응' 절에 실행할 명령이 없음")

    backup = section(lines, "백업·복구", 2)
    if backup is None:
        errors.append("runbook 에 '## 백업·복구' 절이 없음")
    else:
        if not has_command(backup):
            errors.append("runbook '## 백업·복구' 절에 백업·복구 명령이 없음")
        drills = [DRILL.match(l.strip()) for l in backup]
        drills = [d for d in drills if d]
        if not drills:
            errors.append("runbook '## 백업·복구' 절에 '- 마지막 복구 연습: YYYY-MM-DD, 결과: 성공|실패' 줄이 없음")
        else:
            day = datetime.date.fromisoformat(drills[-1].group(1))
            if drills[-1].group(2) == "실패":
                pending.append(f"마지막 복구 연습({day})이 실패함")
            elif (today - day).days > MAX_DRILL_AGE:
                pending.append(f"마지막 복구 연습({day})이 {MAX_DRILL_AGE}일보다 오래됨")

    logging = section(claude_text.splitlines(), "로깅", 2) if claude_text else None
    if not logging or not any(l.strip() for l in logging):
        errors.append("서비스 CLAUDE.md 에 '## 로깅' 절이 없거나 비어 있음")

    if errors:
        return INVALID, errors
    if pending:
        return INCOMPLETE, pending
    return DONE, []


def main(argv):
    ap = argparse.ArgumentParser(description="operate 슬롯 계약 검사")
    ap.add_argument("--repo", default=".")
    a = ap.parse_args(argv)
    repo = pathlib.Path(a.repo)
    cfg = repo / ".a2z" / "cartridges.yml"
    if cfg.is_file() and re.search(r"^\s*deploy\s*:\s*none\b", cfg.read_text(encoding="utf-8"), re.M):
        print("완료\n- 배포하지 않기로 정해 운영할 서비스가 없음 (deploy: none)")
        return DONE
    rb, cl = repo / "docs" / "runbook.md", repo / "CLAUDE.md"
    code, msgs = check(rb.read_text(encoding="utf-8") if rb.is_file() else None,
                       cl.read_text(encoding="utf-8") if cl.is_file() else None)
    print({DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}[code])
    for m in msgs:
        print("- " + m)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
