"""scripts/check-architect.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-architect.py"

spec = importlib.util.spec_from_file_location("check_architect", SCRIPT)
ca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ca)

PERSPECTIVES = ca.load_perspectives()


def build(rows=None, measure=None, adversary=True, head=None, extra_rows=()):
    """완료 상태의 기술 결정 절을 만들고, 인자로 일부를 바꾼다."""
    rows = dict(rows or {})
    head = head if head is not None else (
        "**결정**: 클라이언트 IP는 인그레스가 붙인 헤더만 믿는다\n"
        "**이유**: 앞단이 연결을 다시 맺어 원래 주소가 사라진다\n"
        "**조건**: 인그레스 앞에 다른 프록시가 없다\n"
    )
    lines = ["## 기술 결정: 접속 IP 판단", "", head, "<details>", "<summary>근거</summary>", "",
             "### 관점 점검표", "", "| 묶음 | 관점 | 상태 | 내용 |", "|---|---|---|---|"]
    for group, name in PERSPECTIVES:
        state, body = rows.get(name, ("해당 있음", "고려한 케이스"))
        if state is None:
            continue
        lines.append(f"| {group} | {name} | {state} | {body} |")
    for r in extra_rows:
        lines.append(r)
    lines += ["", "### 실측", ""]
    for name, body in (measure or {}).items():
        lines += [f"#### 실측: {name}", body, ""]
    if adversary:
        lines += ["### 적대적 리뷰", "", adversary if isinstance(adversary, str)
                  else "- 모델: fable\n- XFF 위조 가능 → 반영: 신뢰 프록시 수 고정", ""]
    lines += ["</details>", ""]
    return "\n".join(lines)


FIRST = PERSPECTIVES[0][1]


class CheckTest(unittest.TestCase):
    def code(self, text):
        return ca.check(text, PERSPECTIVES)[0]

    def test_perspectives_loaded(self):
        self.assertEqual(len(PERSPECTIVES), 24)

    def test_complete(self):
        self.assertEqual(self.code(build()), ca.DONE)

    def test_measured_with_result(self):
        t = build(rows={FIRST: ("모름-실측함", "실측함")},
                  measure={FIRST: "- 방법: 헤더 덤프\n- 결과: XFF 비어 있음"})
        self.assertEqual(self.code(t), ca.DONE)

    def test_extra_perspective_allowed(self):
        t = build(extra_rows=["| 기타 | 법규 | 해당 없음 | 국내 서비스만 |"])
        self.assertEqual(self.code(t), ca.DONE)

    def test_missing_perspective(self):
        self.assertEqual(self.code(build(rows={FIRST: (None, None)})), ca.INVALID)

    def test_bad_state(self):
        self.assertEqual(self.code(build(rows={FIRST: ("아마도", "글쎄")})), ca.INVALID)

    def test_empty_body(self):
        self.assertEqual(self.code(build(rows={FIRST: ("해당 없음", "")})), ca.INVALID)

    def test_measured_without_result(self):
        t = build(rows={FIRST: ("모름-실측함", "x")}, measure={FIRST: "- 방법: 헤더 덤프"})
        self.assertEqual(self.code(t), ca.INVALID)

    def test_pending_with_method(self):
        t = build(rows={FIRST: ("모름-실측 대기", "환경 없음")},
                  measure={FIRST: "- 방법: 배포 후 헤더 덤프"})
        self.assertEqual(self.code(t), ca.INCOMPLETE)

    def test_pending_without_method(self):
        t = build(rows={FIRST: ("모름-실측 대기", "환경 없음")})
        self.assertEqual(self.code(t), ca.INVALID)

    def test_no_adversary(self):
        self.assertEqual(self.code(build(adversary=False)), ca.INCOMPLETE)

    def test_adversary_without_model(self):
        self.assertEqual(self.code(build(adversary="- 지적 하나")), ca.INVALID)

    def test_missing_head_line(self):
        t = build(head="**결정**: x\n**이유**: y\n")
        self.assertEqual(self.code(t), ca.INVALID)

    def test_no_section(self):
        self.assertEqual(self.code("# 아무 문서\n"), ca.INVALID)

    def test_worst_section_wins(self):
        t = build() + "\n" + build(adversary=False)
        self.assertEqual(self.code(t), ca.INCOMPLETE)

    def test_cli_exit_code(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write(build(adversary=False))
        r = subprocess.run([sys.executable, str(SCRIPT), f.name], capture_output=True, text=True)
        self.assertEqual(r.returncode, ca.INCOMPLETE)
        self.assertIn("적대적 리뷰", r.stdout)

    def test_cli_missing_file(self):
        r = subprocess.run([sys.executable, str(SCRIPT), "/nonexistent/spec.md"], capture_output=True, text=True)
        self.assertEqual(r.returncode, ca.INVALID)
        self.assertIn("파일이 없음", r.stdout)


if __name__ == "__main__":
    unittest.main()
