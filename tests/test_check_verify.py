"""scripts/check-verify.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-verify.py"
spec = importlib.util.spec_from_file_location("check_verify", SCRIPT)
cv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cv)

SPEC = """# 정산

## 기대값

| 번호 | 요구 | 입력·상황 | 기대 |
|---|---|---|---|
| E1 | R1 | 10000, 3 | 3333, 3333, 3334 |
| E2 | R2 | 360px 화면 | 결과가 보임 |
| E3 | R3 | 저장 | 로그 |
"""

ROWS = [("E1", "계산", "test_E1_remainder", "통과"),
        ("E2", "흐름", "screenshots/e2.png", "통과"),
        ("E3", "외부 효과", "로그: `save result=success`", "통과")]


def body(rows=ROWS, review="- 모델: fable\n- 단언이 약함 → 기각: 값 전체를 비교함",
         unrun="- 없음", drop=()):
    out = ["# 정산: 나누기", ""]
    for name, text in (("무엇이 바뀌었나", "- split 추가"), ("사람이 볼 것", "- 없음")):
        if name not in drop:
            out += [f"## {name}", text, ""]
    if "증거" not in drop:
        out += ["## 증거", "", "| 기대값 | 종류 | 증거 | 결과 |", "|---|---|---|---|"]
        out += [f"| {' | '.join(r)} |" for r in rows] + [""]
    if "적대적 리뷰" not in drop:
        out += ["## 적대적 리뷰", review, ""]
    if "미실행" not in drop:
        out += ["## 미실행", unrun, ""]
    return "\n".join(out)


class CheckVerifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ev = pathlib.Path(self.tmp.name)
        (self.ev / "screenshots").mkdir()
        (self.ev / "screenshots" / "e2.png").write_bytes(b"\x89PNG")

    def tearDown(self):
        self.tmp.cleanup()

    def code(self, b):
        return cv.check(SPEC, b, self.ev)[0]

    def test_complete(self):
        self.assertEqual(self.code(body()), cv.DONE)

    def test_failed_row_is_incomplete(self):
        rows = [ROWS[0][:3] + ("실패",)] + ROWS[1:]
        self.assertEqual(self.code(body(rows)), cv.INCOMPLETE)

    def test_unrun_with_reason(self):
        rows = ROWS[:2] + [("E3", "외부 효과", "-", "미실행")]
        self.assertEqual(self.code(body(rows, unrun="- E3: 로컬에 메일 서버가 없음")), cv.DONE)

    def test_unrun_without_reason(self):
        rows = ROWS[:2] + [("E3", "외부 효과", "-", "미실행")]
        self.assertEqual(self.code(body(rows)), cv.INVALID)

    def test_missing_expectation(self):
        self.assertEqual(self.code(body(ROWS[:2])), cv.INVALID)

    def test_bad_kind(self):
        rows = [("E1", "느낌", "x", "통과")] + ROWS[1:]
        self.assertEqual(self.code(body(rows)), cv.INVALID)

    def test_bad_result(self):
        rows = [("E1", "계산", "x", "아마")] + ROWS[1:]
        self.assertEqual(self.code(body(rows)), cv.INVALID)

    def test_flow_needs_existing_png(self):
        rows = ROWS[:1] + [("E2", "흐름", "screenshots/none.png", "통과")] + ROWS[2:]
        self.assertEqual(self.code(body(rows)), cv.INVALID)
        rows = ROWS[:1] + [("E2", "흐름", "test_e2e_flow", "통과")] + ROWS[2:]
        self.assertEqual(self.code(body(rows)), cv.INVALID)

    def test_external_effect_needs_log(self):
        rows = ROWS[:2] + [("E3", "외부 효과", "test_save", "통과")]
        self.assertEqual(self.code(body(rows)), cv.INVALID)

    def test_review_needs_model_and_item(self):
        self.assertEqual(self.code(body(review="- 지적 하나")), cv.INVALID)
        self.assertEqual(self.code(body(review="- 모델: fable")), cv.INVALID)

    def test_missing_sections(self):
        for name in ("무엇이 바뀌었나", "사람이 볼 것", "증거", "적대적 리뷰", "미실행"):
            with self.subTest(name=name):
                self.assertEqual(self.code(body(drop=(name,))), cv.INVALID)

    def test_cli(self):
        repo = self.ev / "repo"
        (repo / "docs" / "spec").mkdir(parents=True)
        (repo / "docs" / "spec" / "split.md").write_text(SPEC)
        ev = repo / ".a2z" / "tmp" / "evidence" / "split"
        (ev / "screenshots").mkdir(parents=True)
        (ev / "screenshots" / "e2.png").write_bytes(b"\x89PNG")
        (ev / "pr-body.md").write_text(body())
        r = subprocess.run([sys.executable, str(SCRIPT), "docs/spec/split.md"], cwd=repo,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, cv.DONE, r.stdout)
        (ev / "pr-body.md").unlink()
        r = subprocess.run([sys.executable, str(SCRIPT), "docs/spec/split.md"], cwd=repo,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, cv.INVALID)


if __name__ == "__main__":
    unittest.main()
