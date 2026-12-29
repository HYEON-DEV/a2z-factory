"""scripts/check-start.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-start.py"
spec = importlib.util.spec_from_file_location("check_start", SCRIPT)
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)

TOC = """# 새 위키

상태: 승인 (2026-12-29)

- 목적: 메모가 밀리지 않고 찾아지게 한다
- 사용자: 나 혼자, 이 컴퓨터
- 하지 않을 것: 공유, 모바일 앱
- 성공 기준: 4주 뒤 밀린 메모 0개

## 확인한 문제

| 문제 | 근거 | 상태 |
|---|---|---|
| 정리가 밀린다 | 처리 안 한 메모 12개 | 확인됨 |
| 검색이 약한 느낌 | 사용자 답변 | 사용자의 말 |

## 방식

- 고른 방식: 넣을 때 자동 분류
- 이유: 사람이 할 일을 없앤다
- 버린 방식: 지금 것을 고쳐 쓰기(손이 그대로 듦), 노션(비용)
- 남은 위험: 자동 분류가 틀릴 수 있음. 4주 뒤 다시 본다

## 여러 기능에 걸친 결정

(architect가 채운다)

## 만들 기능

1. 메모 자동 넣기: 가장 불확실함
2. 검색: 쌓인 뒤에 필요

## 기능
"""


class CheckStartTest(unittest.TestCase):
    def code(self, text):
        return cs.check(text)[0]

    def test_done_and_draft(self):
        self.assertEqual(cs.check(TOC), (cs.DONE, []))
        self.assertEqual(self.code(TOC.replace("승인 (2026-12-29)", "초안")), cs.INCOMPLETE)

    def test_missing_or_empty_lines(self):
        for label in cs.HEAD + cs.WAY:
            line = next(l for l in TOC.splitlines() if l.startswith(f"- {label}:"))
            for new in ("", f"- {label}:", f"- {label}: <한 줄>"):
                with self.subTest(label=label, new=new):
                    self.assertEqual(self.code(TOC.replace(line, new)), cs.INVALID)

    def test_missing_sections(self):
        for name in ("확인한 문제", "방식", "여러 기능에 걸친 결정", "기능"):
            with self.subTest(name=name):
                self.assertEqual(self.code(TOC.replace(f"## {name}\n", "## 기타\n")), cs.INVALID)

    def test_keep_current_must_be_compared(self):
        self.assertEqual(self.code(TOC.replace("지금 것을 고쳐 쓰기(손이 그대로 듦), ", "")), cs.INVALID)
        chosen = TOC.replace("지금 것을 고쳐 쓰기(손이 그대로 듦), ", "").replace("넣을 때 자동 분류", "지금 것을 고쳐 쓰기")
        self.assertEqual(self.code(chosen), cs.DONE)

    def test_problem_state(self):
        self.assertEqual(self.code(TOC.replace("| 확인됨 |", "| 아마 |")), cs.INVALID)

    def test_planned(self):
        self.assertEqual([p.split(":")[0] for p in cs.planned(TOC)], ["메모 자동 넣기", "검색"])
        empty = TOC.replace("1. 메모 자동 넣기: 가장 불확실함\n2. 검색: 쌓인 뒤에 필요\n", "")
        self.assertEqual(self.code(empty), cs.INVALID)
        self.assertEqual(self.code(empty + "\n- [메모](spec/memo.md)\n"), cs.DONE)

    def test_contract_template_is_not_done(self):
        """계약의 빈 형식을 그대로 두면 통과하지 않는다."""
        text = (ROOT / "contracts" / "start.md").read_text(encoding="utf-8")
        self.assertEqual(self.code(text.split("```markdown\n", 1)[1].split("```", 1)[0]), cs.INVALID)

    def test_cli(self):
        r = subprocess.run([sys.executable, str(SCRIPT), "/없음.md"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
