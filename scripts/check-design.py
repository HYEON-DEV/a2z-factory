#!/usr/bin/env python3
"""design 슬롯의 계약 검사.

기능 스펙의 "## 화면" 절과 서비스의 DESIGN.md 를 읽어 판정한다. 형식은 contracts/design.md 를 따른다.
DESIGN.md 경로를 주지 않으면 기능 스펙이 있는 폴더부터 위로 올라가며 찾는다.

종료 코드
- 0 완료
- 2 형식 오류 (사람이 고르기 전에는 "화면" 절을 쓰지 않으므로 미완은 없다)

사용: python3 scripts/check-design.py <기능 스펙> [DESIGN.md]
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mdlib import section, table_rows  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
LINES = ("고른 안", "이유", "버린 안", "반응형", "접근성")
STATES = ("정상", "빈 화면", "로딩", "오류")
FRONT_KEYS = ("name", "colors", "typography")
HEADINGS = ("Colors", "Typography", "Components", "Do's and Don'ts")


def check_screen(text):
    errors = []
    body = section(text.splitlines(), "화면", 2)
    if body is None:
        return ["기능 스펙에 '## 화면' 절이 없음"]
    for label in LINES:
        if not any(re.match(r"^-\s*%s:\s*\S" % re.escape(label), l.strip()) for l in body):
            errors.append(f"'- {label}:' 줄이 없거나 비어 있음")
    rows = {r[0]: (r[1] if len(r) > 1 else "") for r in table_rows(body)}
    for s in STATES:
        v = rows.get(s)
        if v is None:
            errors.append(f"상태 표에 '{s}' 행이 없음")
        elif not v:
            errors.append(f"상태 '{s}' 의 내용이 비어 있음")
        elif v.startswith("해당 없음") and not re.match(r"해당 없음\s*:\s*\S", v):
            errors.append(f"상태 '{s}' 가 해당 없음이면 이유를 '해당 없음: <이유>' 로 씀")
    return errors


def check_design_md(text):
    if text is None:
        return ["DESIGN.md 가 없음"]
    errors = []
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in [l.strip() for l in lines[1:]]:
        errors.append("DESIGN.md 맨 위에 YAML 머리말(--- … ---)이 없음")
        front = []
    else:
        end = [l.strip() for l in lines[1:]].index("---") + 1
        front = lines[1:end]
    for k in FRONT_KEYS:
        if front and not any(re.match(r"^%s:" % k, l) for l in front):
            errors.append(f"DESIGN.md 머리말에 '{k}' 가 없음")
    for h in HEADINGS:
        if f"## {h}" not in [l.strip() for l in lines]:
            errors.append(f"DESIGN.md 에 '## {h}' 제목이 없음")
    return errors


def check(screen_text, design_text):
    errors = check_screen(screen_text) + check_design_md(design_text)
    return (INVALID, errors) if errors else (DONE, [])


def find_design(spec_path):
    for d in [spec_path.resolve().parent, *spec_path.resolve().parents]:
        if (d / "DESIGN.md").is_file():
            return d / "DESIGN.md"
    return None


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__.strip())
        return INVALID
    spec_path = pathlib.Path(argv[1])
    if not spec_path.is_file():
        print(f"형식 오류\n- 파일이 없음: {spec_path}")
        return INVALID
    design_path = pathlib.Path(argv[2]) if len(argv) == 3 else find_design(spec_path)
    design_text = design_path.read_text(encoding="utf-8") if design_path and design_path.is_file() else None
    code, msgs = check(spec_path.read_text(encoding="utf-8"), design_text)
    print({DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}[code])
    for m in msgs:
        print("- " + m)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
