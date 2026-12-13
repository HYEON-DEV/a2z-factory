"""scripts/check-build.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-build.py"
spec = importlib.util.spec_from_file_location("check_build", SCRIPT)
cb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cb)

SPEC = """# 정산

상태: 승인 (2026-12-14)

## 요구

| 번호 | 요구 | 결정 | 이유 |
|---|---|---|---|
| R1 | 나눈다 | 남는 원은 마지막 사람 | 요청 |

## 기대값

| 번호 | 요구 | 입력·상황 | 기대 |
|---|---|---|---|
| E1 | R1 | 10000, 3 | 3333, 3333, 3334 |
| E2 | R1 | 0명 | 오류 |
"""

TEST_OK = '''import unittest

class T(unittest.TestCase):
    def test_split(self):  # E1
        pass

    def test_zero(self):  # E2
        pass
'''


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


class Repo:
    def __init__(self, test_cmd="python3 -c 'raise SystemExit(0)'"):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.tmp.name)
        git(self.path, "init", "-q")
        git(self.path, "config", "user.email", "t@example.com")
        git(self.path, "config", "user.name", "t")
        (self.path / "docs" / "spec").mkdir(parents=True)
        (self.path / "docs" / "spec" / "split.md").write_text(SPEC)
        (self.path / "CLAUDE.md").write_text(f"# 정산\n\n## 명령\n\n- 테스트: {test_cmd}\n")
        (self.path / "tests").mkdir()

    def write_test(self, text, name="test_split.py"):
        (self.path / "tests" / name).write_text(text)

    def commit(self):
        git(self.path, "add", "-A")
        git(self.path, "commit", "-q", "-m", "c")
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.path,
                              capture_output=True, text=True).stdout.strip()

    def check(self, base):
        return cb.check(self.path / "docs" / "spec" / "split.md", self.path, base)[0]


class CheckBuildTest(unittest.TestCase):
    def setUp(self):
        self.r = Repo()

    def tearDown(self):
        self.r.tmp.cleanup()

    def test_new_tests_from_empty_base(self):
        self.r.write_test(TEST_OK)
        self.assertEqual(self.r.check(cb.EMPTY_TREE), cb.DONE)

    def test_missing_expectation_trace(self):
        self.r.write_test(TEST_OK.replace("# E2", ""))
        self.assertEqual(self.r.check(cb.EMPTY_TREE), cb.INCOMPLETE)

    def test_failing_test_command(self):
        r = Repo(test_cmd="python3 -c 'raise SystemExit(1)'")
        r.write_test(TEST_OK)
        self.assertEqual(r.check(cb.EMPTY_TREE), cb.INCOMPLETE)
        r.tmp.cleanup()

    def test_no_test_command(self):
        (self.r.path / "CLAUDE.md").write_text("# 정산\n")
        self.r.write_test(TEST_OK)
        self.assertEqual(self.r.check(cb.EMPTY_TREE), cb.INVALID)

    def test_skip_added_after_base(self):
        self.r.write_test(TEST_OK)
        base = self.r.commit()
        self.r.write_test(TEST_OK.replace("    def test_zero", "    @unittest.skip('x')\n    def test_zero"))
        self.assertEqual(self.r.check(base), cb.INVALID)

    def test_skip_already_in_base_is_not_new(self):
        self.r.write_test(TEST_OK.replace("    def test_zero", "    @unittest.skip('x')\n    def test_zero"))
        base = self.r.commit()
        self.assertEqual(self.r.check(base), cb.DONE)

    def test_marker_removed_after_base(self):
        self.r.write_test(TEST_OK)
        base = self.r.commit()
        self.r.write_test(TEST_OK.replace("  # E2", "") + "\n# E2 은 다른 파일로 옮김\n".replace("E2", "x"))
        self.assertEqual(self.r.check(base), cb.INVALID)

    def test_marker_moved_to_other_file_is_fine(self):
        self.r.write_test(TEST_OK)
        base = self.r.commit()
        self.r.write_test(TEST_OK.replace("  # E2", ""))
        self.r.write_test("def test_zero():  # E2\n    pass\n", name="test_zero.py")
        self.assertEqual(self.r.check(base), cb.DONE)

    def test_test_file_deleted_after_base(self):
        self.r.write_test(TEST_OK)
        self.r.write_test("def test_x():\n    pass\n", name="test_extra.py")
        base = self.r.commit()
        (self.r.path / "tests" / "test_extra.py").unlink()
        self.assertEqual(self.r.check(base), cb.INVALID)

    def test_java_and_js_patterns(self):
        self.assertTrue(cb.is_test_file("src/test/java/a/SplitTest.java"))
        self.assertTrue(cb.is_test_file("web/split.test.ts"))
        self.assertTrue(cb.is_test_file("tests/test_split.py"))
        self.assertFalse(cb.is_test_file("src/main/java/a/Split.java"))
        self.assertFalse(cb.is_test_file("node_modules/x/a.test.js"))
        self.assertEqual(cb.count_skips("@Disabled\nvoid a(){}\nit.skip('x')\nxit('y')\n"), 3)

    def test_marker_in_test_name(self):
        self.assertEqual(cb.markers("def test_E1_remainder():\n    pass\nvoid e2Case() {} // E2, E3"), {"E1", "E2", "E3"})
        self.assertEqual(cb.markers("TYPE1 E10x VE3 E4b"), set())

    def test_cli(self):
        self.r.write_test(TEST_OK)
        r = subprocess.run([sys.executable, str(SCRIPT), "docs/spec/split.md", "--base", cb.EMPTY_TREE],
                           cwd=self.r.path, capture_output=True, text=True)
        self.assertEqual(r.returncode, cb.DONE, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
