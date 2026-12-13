"""scripts/check-spec.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-spec.py"
spec = importlib.util.spec_from_file_location("check_spec", SCRIPT)
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)

REQ = [("R1", "마감일을 정할 수 있다", "날짜만, 시각 없음", "사용자가 하루 단위로 생각한다"),
       ("R2", "지난 일은 빨갛게 보인다", "오늘 자정 기준", "늦은 일을 놓치지 않게")]
EXP = [("E1", "R1", "마감일 2026-12-20 입력", "저장되고 목록에 보임"),
       ("E2", "R1", "빈 값", "마감일 없음으로 저장"),
       ("E3", "R2", "마감일이 어제", "빨간색")]
PRE = [("배포: 로컬 docker compose", "확인됨", "사용자 답변"),
       ("시간대: Asia/Seoul 고정", "미확인", "해외 사용자 계획 모름")]


def build(state="승인 (2026-12-14)", req=REQ, exp=EXP, pre=PRE, unknown=("없음",),
          drop=()):
    out = ["# 마감일", ""]
    if state is not None:
        out += [f"상태: {state}", ""]
    if "요구" not in drop:
        out += ["## 요구", "", "| 번호 | 요구 | 결정 | 이유 |", "|---|---|---|---|"]
        out += [f"| {' | '.join(r)} |" for r in req] + [""]
    if "기대값" not in drop:
        out += ["## 기대값", "", "| 번호 | 요구 | 입력·상황 | 기대 |", "|---|---|---|---|"]
        out += [f"| {' | '.join(r)} |" for r in exp] + [""]
    if "전제" not in drop:
        out += ["## 전제", "", "| 전제 | 상태 | 근거 |", "|---|---|---|"]
        out += [f"| {' | '.join(r)} |" for r in pre] + [""]
    if "기술 결정" not in drop:
        out += ["## 기술 결정", "", "(architect가 채운다)", ""]
    out += ["## 미확인", ""] + [f"- {u}" for u in unknown] + [""]
    return "\n".join(out)


class CheckSpecTest(unittest.TestCase):
    def code(self, text):
        return cs.check(text)[0]

    def test_approved_complete(self):
        self.assertEqual(self.code(build()), cs.DONE)

    def test_draft_is_incomplete(self):
        self.assertEqual(self.code(build(state="초안")), cs.INCOMPLETE)

    def test_unknown_left_is_incomplete(self):
        self.assertEqual(self.code(build(unknown=("알림 채널: 사람이 정함",))), cs.INCOMPLETE)

    def test_no_state_line(self):
        self.assertEqual(self.code(build(state=None)), cs.INVALID)

    def test_bad_state(self):
        self.assertEqual(self.code(build(state="검토 중")), cs.INVALID)

    def test_missing_reason(self):
        req = [("R1", "마감일", "날짜만", ""), REQ[1]]
        self.assertEqual(self.code(build(req=req)), cs.INVALID)

    def test_bad_requirement_id(self):
        req = [("1", "마감일", "날짜만", "이유"), REQ[1]]
        self.assertEqual(self.code(build(req=req)), cs.INVALID)

    def test_requirement_without_expectation(self):
        exp = [e for e in EXP if e[1] != "R2"]
        self.assertEqual(self.code(build(exp=exp)), cs.INVALID)

    def test_expectation_row_for_two_requirements(self):
        exp = [("E1", "R1, R2", "마감일이 어제", "저장되고 빨간색")]
        self.assertEqual(self.code(build(exp=exp)), cs.DONE)

    def test_expectation_for_unknown_requirement(self):
        exp = EXP + [("E4", "R9", "x", "y")]
        self.assertEqual(self.code(build(exp=exp)), cs.INVALID)

    def test_empty_expectation_cell(self):
        exp = EXP + [("E4", "R1", "공백만", "")]
        self.assertEqual(self.code(build(exp=exp)), cs.INVALID)

    def test_bad_expectation_id(self):
        exp = EXP + [("4", "R1", "x", "y")]
        self.assertEqual(self.code(build(exp=exp)), cs.INVALID)

    def test_duplicate_expectation_id(self):
        exp = EXP + [("E1", "R1", "x", "y")]
        self.assertEqual(self.code(build(exp=exp)), cs.INVALID)

    def test_bad_premise_state(self):
        pre = [("배포", "아마", "x")]
        self.assertEqual(self.code(build(pre=pre)), cs.INVALID)

    def test_missing_sections(self):
        for name in ("요구", "기대값", "전제", "기술 결정"):
            with self.subTest(name=name):
                self.assertEqual(self.code(build(drop=(name,))), cs.INVALID)

    def test_cli(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write(build(state="초안"))
        r = subprocess.run([sys.executable, str(SCRIPT), f.name], capture_output=True, text=True)
        self.assertEqual(r.returncode, cs.INCOMPLETE)
        self.assertIn("초안", r.stdout)
        r = subprocess.run([sys.executable, str(SCRIPT), "/nonexistent.md"], capture_output=True, text=True)
        self.assertEqual(r.returncode, cs.INVALID)


if __name__ == "__main__":
    unittest.main()
