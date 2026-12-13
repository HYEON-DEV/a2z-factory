#!/usr/bin/env python3
"""architect 슬롯의 계약 검사.

파일 안의 "## 기술 결정:" 절을 전부 읽어 판정한다.
형식은 skills/architect/output-format.md, 관점 목록은 skills/architect/checklist.md 의 표를 따른다.

종료 코드
- 0 완료: 계약을 모두 채움
- 1 미완: 형식은 맞지만 남은 단계가 있음 (실측 대기, 적대적 리뷰 없음)
- 2 형식 오류: 빈칸, 정해지지 않은 상태 값, 근거 없는 실측 등

사용: python3 scripts/check-architect.py <파일>
"""
import pathlib
import re
import sys

DONE, INCOMPLETE, INVALID = 0, 1, 2
STATES = {"해당 있음", "해당 없음", "모름-실측함", "모름-실측 대기"}
CHECKLIST = pathlib.Path(__file__).resolve().parent.parent / "skills" / "architect" / "checklist.md"


def table_rows(lines):
    """마크다운 표의 데이터 행을 칸 목록으로 돌려준다. 머리글과 구분선은 건너뛴다."""
    rows = []
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows[1:]  # 첫 행은 머리글


def section(lines, title, level):
    """제목(level 개의 #) 아래부터 같은 수준 이상의 다음 제목 전까지."""
    out, inside = [], False
    pat = re.compile(r"^(#{1,%d}) " % level)
    for line in lines:
        if inside and pat.match(line):
            break
        if inside:
            out.append(line)
        elif line.strip() == "#" * level + " " + title:
            inside = True
    return out if inside else None


def load_perspectives(path=CHECKLIST):
    lines = path.read_text(encoding="utf-8").splitlines()
    body = section(lines, "관점", 2) or []
    return [(r[0], r[1]) for r in table_rows(body) if len(r) >= 2]


def check_one(lines, perspectives):
    errors, pending = [], []

    for label in ("결정", "이유", "조건"):
        if not any(re.match(r"^\*\*%s\*\*:\s*\S" % label, l.strip()) for l in lines):
            errors.append(f"맨 위 '**{label}**:' 줄이 없거나 비어 있음")

    table = section(lines, "관점 점검표", 3)
    rows = {}
    if table is None:
        errors.append("'### 관점 점검표' 절이 없음")
    else:
        for r in table_rows(table):
            if len(r) < 4:
                errors.append(f"점검표 행의 칸이 4개가 아님: {' | '.join(r)}")
                continue
            _, name, state, body = r[:4]
            if state not in STATES:
                errors.append(f"'{name}' 상태 값이 정해진 넷이 아님: '{state}'")
            if not body:
                errors.append(f"'{name}' 내용이 비어 있음")
            rows[name] = state
        for _, name in perspectives:
            if name not in rows:
                errors.append(f"점검표에 관점 '{name}' 이 없음")

    measure = section(lines, "실측", 3) or []
    for name, state in rows.items():
        if not state.startswith("모름"):
            continue
        sub = section(measure, f"실측: {name}", 4)
        need = "결과" if state == "모름-실측함" else "방법"
        if sub is None or not any(re.match(r"^-?\s*%s:\s*\S" % need, l.strip()) for l in sub):
            errors.append(f"'{name}' 은 {state} 인데 '#### 실측: {name}' 아래 '{need}:' 가 없음")
        if state == "모름-실측 대기":
            pending.append(name)

    adv = section(lines, "적대적 리뷰", 3)
    if adv is None:
        pending.append("적대적 리뷰")
        no_adv = True
    else:
        no_adv = False
        if not any(re.match(r"^-?\s*모델:\s*\S", l.strip()) for l in adv):
            errors.append("적대적 리뷰 절에 '모델:' 줄이 없음")
        if not [l for l in adv if l.strip().startswith("-") and "모델:" not in l]:
            errors.append("적대적 리뷰 절에 지적 항목이 없음")

    if errors:
        return INVALID, errors
    if pending:
        msgs = [f"실측 대기: {n}" for n in pending if n != "적대적 리뷰"]
        if no_adv:
            msgs.append("적대적 리뷰를 아직 하지 않음")
        return INCOMPLETE, msgs
    return DONE, []


def check(text, perspectives):
    lines = text.splitlines()
    starts = [i for i, l in enumerate(lines) if l.startswith("## 기술 결정:")]
    if not starts:
        return INVALID, ["'## 기술 결정:' 절이 없음"]
    worst, msgs = DONE, []
    for n, s in enumerate(starts):
        end = next((i for i in range(s + 1, len(lines)) if re.match(r"^#{1,2} ", lines[i])), len(lines))
        code, m = check_one(lines[s:end], perspectives)
        worst = max(worst, code)
        msgs += [f"[{lines[s][3:].strip()}] {x}" for x in m]
    return worst, msgs


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip())
        return INVALID
    path = pathlib.Path(argv[1])
    if not path.is_file():
        print(f"형식 오류\n- 파일이 없음: {path}")
        return INVALID
    code, msgs = check(path.read_text(encoding="utf-8"), load_perspectives())
    print({DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}[code])
    for m in msgs:
        print("- " + m)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
