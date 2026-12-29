"""scripts/check-ship.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-ship.py"
spec = importlib.util.spec_from_file_location("check_ship", SCRIPT)
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)


def judgment(stop="- 없음", cond="- 화면 계산이 JS로 따로 있음: 첫 주 관찰", later="- 소수 금액 거절",
             security="- 보안 점검(fable): 바로 고칠 것 0 · 사람이 정할 것 1", drop=()):
    out = ["# 정산: 나누기", "", "## 증거", "(생략)", "", "## 출시 판단", ""]
    if "security" not in drop:
        out += [security, ""]
    for name, body in (("출시 중단", stop), ("조건부 출시", cond), ("출시 후 개선", later)):
        if name not in drop:
            out += [f"### {name}", body, ""]
    return "\n".join(out)


class CheckShipTest(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(cs.check_pr(judgment())[0], cs.DONE)

    def test_stop_item_blocks(self):
        self.assertEqual(cs.check_pr(judgment(stop="- 남의 정산이 보임"))[0], cs.INCOMPLETE)

    def test_missing_bucket(self):
        for name in ("출시 중단", "조건부 출시", "출시 후 개선"):
            with self.subTest(name=name):
                self.assertEqual(cs.check_pr(judgment(drop=(name,)))[0], cs.INVALID)

    def test_empty_bucket(self):
        self.assertEqual(cs.check_pr(judgment(cond=""))[0], cs.INVALID)

    def test_missing_security_line(self):
        self.assertEqual(cs.check_pr(judgment(drop=("security",)))[0], cs.INVALID)

    def test_missing_section(self):
        self.assertEqual(cs.check_pr("# x\n\n## 증거\n")[0], cs.INVALID)

    def test_issue_needs_closes(self):
        self.assertEqual(cs.check_pr(judgment(), issue=12)[0], cs.INVALID)
        self.assertEqual(cs.check_pr("Closes #12\n\n" + judgment(), issue=12)[0], cs.DONE)
        self.assertEqual(cs.check_pr("Closes #123\n\n" + judgment(), issue=12)[0], cs.INVALID)
        self.assertEqual(cs.check_pr("fixes #12\n\n" + judgment(), issue=12)[0], cs.DONE)

    def test_cli_issue_from_spec(self):
        with tempfile.TemporaryDirectory() as d:
            repo = pathlib.Path(d)
            (repo / "docs" / "spec").mkdir(parents=True)
            (repo / "docs" / "spec" / "split.md").write_text("# 정산\n\n이슈: #7 (u)\n상태: 초안\n")
            ev = repo / ".a2z" / "tmp" / "evidence" / "split"
            ev.mkdir(parents=True)
            (ev / "pr-body.md").write_text(judgment())
            run = lambda: subprocess.run([sys.executable, str(SCRIPT), "docs/spec/split.md"],
                                         cwd=repo, capture_output=True, text=True)
            r = run()
            self.assertEqual(r.returncode, cs.INVALID)
            self.assertIn("Closes #7", r.stdout)
            (ev / "pr-body.md").write_text("Closes #7\n\n" + judgment())
            self.assertEqual(run().returncode, cs.DONE)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            repo = pathlib.Path(d)
            (repo / "docs" / "spec").mkdir(parents=True)
            (repo / "docs" / "spec" / "split.md").write_text("# 정산\n")
            ev = repo / ".a2z" / "tmp" / "evidence" / "split"
            ev.mkdir(parents=True)
            (ev / "pr-body.md").write_text(judgment())
            run = lambda *a: subprocess.run([sys.executable, str(SCRIPT), "docs/spec/split.md", *a],
                                            cwd=repo, capture_output=True, text=True)
            self.assertEqual(run().returncode, cs.DONE)
            (ev / "pr-body.md").write_text(judgment(stop="- 남의 정산이 보임"))
            self.assertEqual(run().returncode, cs.INCOMPLETE)


if __name__ == "__main__":
    unittest.main()
