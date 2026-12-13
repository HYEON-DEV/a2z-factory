#!/usr/bin/env python3
"""spec 슬롯의 계약 검사.

기능 스펙 파일(docs/spec/<기능>.md) 하나를 읽어 판정한다. 형식은 contracts/spec.md 를 따른다.

종료 코드
- 0 완료: 형식을 모두 채웠고 상태가 승인
- 1 미완: 형식은 맞지만 상태가 초안이거나 미확인 항목이 남음
- 2 형식 오류: 빈칸, 이유 없는 결정, 기대값 없는 요구 등

사용: python3 scripts/check-spec.py <파일>
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mdlib import section, table_rows  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
PREMISE_STATES = {"확인됨", "미확인"}


def check(text):
    lines = text.splitlines()
    errors, pending = [], []

    state = next((l.strip() for l in lines if l.strip().startswith("상태:")), None)
    if state is None:
        errors.append("'상태:' 줄이 없음")
    elif re.fullmatch(r"상태:\s*초안", state):
        pending.append("상태가 초안: 사람 승인 전")
    elif not re.fullmatch(r"상태:\s*승인 \(\d{4}-\d{2}-\d{2}\)", state):
        errors.append(f"상태 값은 '초안' 또는 '승인 (YYYY-MM-DD)': {state}")

    reqs = section(lines, "요구", 2)
    ids = []
    if reqs is None:
        errors.append("'## 요구' 절이 없음")
    else:
        rows = table_rows(reqs)
        if not rows:
            errors.append("요구 표에 행이 없음")
        for r in rows:
            if len(r) < 4:
                errors.append(f"요구 행의 칸이 4개가 아님: {' | '.join(r)}")
                continue
            rid, what, decision, reason = r[:4]
            if not re.fullmatch(r"R\d+", rid):
                errors.append(f"요구 번호는 R1, R2… 형식: '{rid}'")
            for label, v in (("요구", what), ("결정", decision), ("이유", reason)):
                if not v:
                    errors.append(f"{rid} 의 {label} 칸이 비어 있음")
            ids.append(rid)

    exp = section(lines, "기대값", 2)
    covered, eids = set(), set()
    if exp is None:
        errors.append("'## 기대값' 절이 없음")
    else:
        for r in table_rows(exp):
            if len(r) < 4 or not all(r[:4]):
                errors.append(f"기대값 행의 칸이 4개가 아니거나 빈 칸이 있음: {' | '.join(r)}")
                continue
            eid = r[0]
            if not re.fullmatch(r"E\d+", eid):
                errors.append(f"기대값 번호는 E1, E2… 형식: '{eid}'")
            elif eid in eids:
                errors.append(f"기대값 번호가 겹침: {eid}")
            eids.add(eid)
            for rid in re.split(r"[,\s]+", r[1].strip()):
                if rid and rid not in ids:
                    errors.append(f"기대값이 없는 요구 번호를 가리킴: {rid}")
                covered.add(rid)
        for rid in ids:
            if rid not in covered:
                errors.append(f"{rid} 의 기대값 행이 없음")

    pre = section(lines, "전제", 2)
    if pre is None:
        errors.append("'## 전제' 절이 없음")
    else:
        rows = table_rows(pre)
        if not rows:
            errors.append("전제 표에 행이 없음")
        for r in rows:
            if len(r) < 3 or not r[0] or not r[2]:
                errors.append(f"전제 행에 빈 칸이 있음: {' | '.join(r)}")
            elif r[1] not in PREMISE_STATES:
                errors.append(f"전제 상태는 확인됨 / 미확인: '{r[1]}'")

    if section(lines, "기술 결정", 2) is None and not any(l.startswith("## 기술 결정:") for l in lines):
        errors.append("'## 기술 결정' 자리가 없음 (architect가 채울 칸)")

    unknown = section(lines, "미확인", 2) or []
    items = [l.strip()[1:].strip() for l in unknown if l.strip().startswith("-")]
    left = [i for i in items if i and i != "없음"]
    if left:
        pending.append(f"미확인 {len(left)}개 남음")

    if errors:
        return INVALID, errors
    if pending:
        return INCOMPLETE, pending
    return DONE, []


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip())
        return INVALID
    path = pathlib.Path(argv[1])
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
