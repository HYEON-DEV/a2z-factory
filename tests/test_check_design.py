"""scripts/check-design.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-design.py"
spec = importlib.util.spec_from_file_location("check_design", SCRIPT)
cd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cd)

LINES = {
    "고른 안": "B. 목록 위에 정렬 탭, 마감일은 행 오른쪽",
    "이유": "폰에서 한 손으로 정렬을 바꾸기 쉽다고 함",
    "버린 안": "A 사이드바(폰에서 숨겨짐), C 모달(한 번 더 눌러야 함)",
    "반응형": "기준 360px. 600px 아래에서 날짜가 제목 아래로 내려감",
    "접근성": "탭은 키보드로 이동, 지난 마감은 색과 함께 '지남' 글자, 대비 4.5:1",
}
STATES = {"정상": "할 일 행과 마감일", "빈 화면": "할 일이 없다는 안내와 추가 버튼",
          "로딩": "행 모양 자리 표시", "오류": "다시 시도 버튼과 안내"}


def screen(lines=None, states=None, drop_section=False):
    lines = dict(LINES, **(lines or {}))
    states = dict(STATES, **(states or {}))
    if drop_section:
        return "# 마감일\n\n## 요구\n"
    out = ["# 마감일", "", "## 화면", ""]
    out += [f"- {k}: {v}" for k, v in lines.items() if v is not None]
    out += ["", "| 상태 | 보이는 것 |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in states.items() if v is not None]
    out += ["", "## 기술 결정", ""]
    return "\n".join(out)


DESIGN = """---
name: 할 일
description: 혼자 쓰는 할 일 목록
colors:
  primary: "#2f5d50"
typography:
  body:
    fontFamily: "Pretendard, sans-serif"
---

# Design System: 할 일

## Overview
조용한 종이 노트.

## Colors
- **Ink** (#1f1f1f): 본문

## Typography
본문 16px.

## Components
버튼, 탭, 행.

## Do's and Don'ts
### Do:
- **Do** 지난 마감은 글자로도 알린다
"""


class CheckDesignTest(unittest.TestCase):
    def code(self, s, d=DESIGN):
        return cd.check(s, d)[0]

    def test_complete(self):
        self.assertEqual(self.code(screen()), cd.DONE)

    def test_state_not_applicable_with_reason(self):
        self.assertEqual(self.code(screen(states={"로딩": "해당 없음: 화면에 데이터가 이미 있음"})), cd.DONE)

    def test_no_section(self):
        self.assertEqual(self.code(screen(drop_section=True)), cd.INVALID)

    def test_missing_line(self):
        for k in LINES:
            with self.subTest(k=k):
                self.assertEqual(self.code(screen(lines={k: None})), cd.INVALID)

    def test_empty_line(self):
        self.assertEqual(self.code(screen(lines={"이유": ""})), cd.INVALID)

    def test_missing_state(self):
        for k in STATES:
            with self.subTest(k=k):
                self.assertEqual(self.code(screen(states={k: None})), cd.INVALID)

    def test_not_applicable_without_reason(self):
        self.assertEqual(self.code(screen(states={"로딩": "해당 없음"})), cd.INVALID)

    def test_design_missing(self):
        self.assertEqual(self.code(screen(), None), cd.INVALID)

    def test_design_without_frontmatter_key(self):
        self.assertEqual(self.code(screen(), DESIGN.replace("colors:\n  primary: \"#2f5d50\"\n", "")), cd.INVALID)

    def test_design_without_heading(self):
        self.assertEqual(self.code(screen(), DESIGN.replace("## Components\n", "")), cd.INVALID)

    def test_cli_finds_design_upward(self):
        with tempfile.TemporaryDirectory() as d:
            repo = pathlib.Path(d)
            (repo / "docs" / "spec").mkdir(parents=True)
            f = repo / "docs" / "spec" / "due.md"
            f.write_text(screen())
            r = subprocess.run([sys.executable, str(SCRIPT), str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, cd.INVALID)
            self.assertIn("DESIGN.md", r.stdout)
            (repo / "DESIGN.md").write_text(DESIGN)
            r = subprocess.run([sys.executable, str(SCRIPT), str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, cd.DONE, r.stdout)


if __name__ == "__main__":
    unittest.main()
