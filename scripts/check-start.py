#!/usr/bin/env python3
"""start 슬롯의 계약 검사.

서비스 목차 docs/spec.md 를 읽어 판정한다. 형식은 contracts/start.md 를 따른다.
"만들 기능"과 "기능"이 둘 다 비면 다음에 만들 것이 없으므로 형식 오류다.

종료 코드: 0 완료, 1 미완(승인 전), 2 형식 오류

사용: python3 scripts/check-start.py [docs/spec.md]
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mdlib import section, table_rows  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
HEAD = ("목적", "사용자", "하지 않을 것", "성공 기준")
WAY = ("고른 방식", "이유", "버린 방식", "남은 위험")
FACT = ("확인됨", "사용자의 말")
KEEP = "지금 것을 고쳐 쓰기"


def value(lines, label):
    """'- <이름>: <값>' 의 값. 값이 비었거나 <자리 표시> 그대로면 빈 문자열, 줄이 없으면 None."""
    for l in lines:
        m = re.match(r"^-\s*%s\s*:\s*(.*)$" % re.escape(label), l.strip())
        if m:
            v = m.group(1).strip()
            return "" if re.fullmatch(r"<[^>]*>", v) else v
    return None


def planned(text):
    """아직 열지 않은 '만들 기능' 목록."""
    out = []
    for l in section(text.splitlines(), "만들 기능", 2) or []:
        m = re.match(r"^\d+\.\s+(\S.*)$", l.strip())
        if m and not m.group(1).startswith("<"):
            out.append(m.group(1))
    return out


def check(text):
    lines = text.splitlines()
    head = lines[:next((i for i, l in enumerate(lines) if l.startswith("## ")), len(lines))]
    errors, pending = [], []

    state = next((l.strip() for l in head if l.strip().startswith("상태:")), None)
    if state is None:
        errors.append("머리에 '상태:' 줄이 없음")
    elif re.fullmatch(r"상태:\s*초안", state):
        pending.append("상태가 초안: 사람 승인 전")
    elif not re.fullmatch(r"상태:\s*승인 \(\d{4}-\d{2}-\d{2}\)", state):
        errors.append(f"상태 값은 '초안' 또는 '승인 (YYYY-MM-DD)': {state}")
    for label in HEAD:
        if not value(head, label):
            errors.append(f"'- {label}:' 줄이 없거나 비어 있음")

    rows = table_rows(section(lines, "확인한 문제", 2) or [])
    if not rows:
        errors.append("'## 확인한 문제' 표에 행이 없음")
    for r in rows:
        if len(r) < 3 or not all(r[:3]):
            errors.append(f"확인한 문제 행에 빈 칸이 있음: {' | '.join(r)}")
        elif r[2] not in FACT:
            errors.append(f"문제 상태는 확인됨 / 사용자의 말: '{r[2]}'")

    way = section(lines, "방식", 2)
    if way is None:
        errors.append("'## 방식' 절이 없음")
    else:
        for label in WAY:
            if not value(way, label):
                errors.append(f"방식에 '- {label}:' 줄이 없거나 비어 있음")
        if KEEP not in (value(way, "고른 방식") or "") + (value(way, "버린 방식") or ""):
            errors.append(f"'{KEEP}'를 비교하지 않음: 고른 방식이나 버린 방식에 있어야 함")

    if section(lines, "여러 기능에 걸친 결정", 2) is None:
        errors.append("'## 여러 기능에 걸친 결정' 자리가 없음 (architect가 채울 칸)")
    done = section(lines, "기능", 2)
    if done is None:
        errors.append("'## 기능' 자리가 없음 (intake가 링크를 더할 칸)")
    if not planned(text) and not any("](spec/" in l for l in done or []):
        errors.append("'## 만들 기능'에 '1. <기능>: <이유>' 줄이 없음")

    if errors:
        return INVALID, errors
    return (INCOMPLETE, pending) if pending else (DONE, [])


def main(argv):
    path = pathlib.Path(argv[1] if len(argv) > 1 else "docs/spec.md")
    if not path.is_file():
        print(f"형식 오류\n- 파일이 없음: {path}")
        return INVALID
    code, msgs = check(path.read_text(encoding="utf-8"))
    print({DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}[code])
    for m in msgs:
        print("- " + m)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
