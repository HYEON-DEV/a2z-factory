#!/usr/bin/env python3
"""verify 슬롯의 계약 검사.

증거 폴더(.a2z/tmp/evidence/<기능>/)의 pr-body.md 를 기능 스펙의 기대값 번호와 맞춰 판정한다.
형식은 contracts/verify.md 를 따른다.

종료 코드
- 0 완료: 모든 기대값에 맞는 증거, 실패 없음 (이유가 적힌 미실행은 허용)
- 1 미완: 결과가 실패인 행이 있음
- 2 형식 오류: 절·행 누락, 종류에 맞지 않는 증거, 이유 없는 미실행, 적대적 리뷰 없음

사용: python3 scripts/check-verify.py <기능 스펙> [증거 폴더]
     증거 폴더를 주지 않으면 <저장소>/.a2z/tmp/evidence/<기능 스펙 파일 이름>/
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mdlib import section, table_rows  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
KINDS = {"계산", "연결", "흐름", "외부 효과"}
RESULTS = {"통과", "실패", "미실행"}
SECTIONS = ("무엇이 바뀌었나", "사람이 볼 것", "증거", "적대적 리뷰", "미실행")


def expectation_ids(spec_text):
    rows = table_rows(section(spec_text.splitlines(), "기대값", 2) or [])
    return [r[0] for r in rows if r and re.fullmatch(r"E\d+", r[0])]


def check(spec_text, body_text, evidence_dir):
    evidence_dir = pathlib.Path(evidence_dir)
    lines = body_text.splitlines()
    errors, pending = [], []
    for name in SECTIONS:
        if section(lines, name, 2) is None:
            errors.append(f"pr-body.md 에 '## {name}' 절이 없음")

    unrun_text = "\n".join(section(lines, "미실행", 2) or [])
    seen = set()
    for r in table_rows(section(lines, "증거", 2) or []):
        if len(r) < 4:
            errors.append(f"증거 행의 칸이 4개가 아님: {' | '.join(r)}")
            continue
        eids, kind, ev, result = r[0], r[1], r[2], r[3]
        for eid in re.split(r"[,\s]+", eids):
            if eid:
                seen.add(eid)
        if kind not in KINDS:
            errors.append(f"{eids} 종류는 계산 / 연결 / 흐름 / 외부 효과: '{kind}'")
        if result not in RESULTS:
            errors.append(f"{eids} 결과는 통과 / 실패 / 미실행: '{result}'")
            continue
        if result == "미실행":
            if not all(re.search(r"%s\s*:\s*\S" % re.escape(e), unrun_text) for e in eids.replace(",", " ").split()):
                errors.append(f"{eids} 가 미실행인데 '## 미실행' 절에 '{eids}: <이유>' 가 없음")
            continue
        if kind == "흐름":
            pngs = re.findall(r"[\w./-]+\.png", ev)
            if not pngs:
                errors.append(f"{eids} 는 흐름인데 화면 캡처(.png) 경로가 없음")
            for p in pngs:
                if not (evidence_dir / p).is_file():
                    errors.append(f"{eids} 의 화면 캡처 파일이 없음: {p}")
        if kind == "외부 효과" and not re.search(r"로그\s*:\s*\S", ev):
            errors.append(f"{eids} 는 외부 효과인데 '로그: <발췌>' 가 없음")
        if not ev or ev == "-":
            errors.append(f"{eids} 의 증거 칸이 비어 있음")
        if result == "실패":
            pending.append(f"{eids} 결과가 실패")

    for e in expectation_ids(spec_text):
        if e not in seen:
            errors.append(f"증거 표에 {e} 가 없음")

    review = section(lines, "적대적 리뷰", 2)
    if review is not None:
        if not any(re.match(r"^-?\s*모델:\s*\S", l.strip()) for l in review):
            errors.append("적대적 리뷰에 '모델:' 줄이 없음")
        if not [l for l in review if l.strip().startswith("-") and "모델:" not in l]:
            errors.append("적대적 리뷰에 지적 항목이 없음")

    if errors:
        return INVALID, errors
    if pending:
        return INCOMPLETE, pending
    return DONE, []


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__.strip())
        return INVALID
    spec_path = pathlib.Path(argv[1])
    if not spec_path.is_file():
        print(f"형식 오류\n- 파일이 없음: {spec_path}")
        return INVALID
    if len(argv) == 3:
        ev = pathlib.Path(argv[2])
    else:
        repo = spec_path.resolve().parent.parent.parent
        ev = repo / ".a2z" / "tmp" / "evidence" / spec_path.stem
    body = ev / "pr-body.md"
    if not body.is_file():
        print(f"형식 오류\n- PR 본문 초안이 없음: {body}")
        return INVALID
    code, msgs = check(spec_path.read_text(encoding="utf-8"), body.read_text(encoding="utf-8"), ev)
    print({DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}[code])
    for m in msgs:
        print("- " + m)
    unrun = [l.strip() for l in (section(body.read_text(encoding="utf-8").splitlines(), "미실행", 2) or [])
             if l.strip().startswith("-") and l.strip() != "- 없음"]
    for u in unrun:
        print("- 미실행 " + u.lstrip("- "))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
