"""scripts/check-intake.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-intake.py"
spec = importlib.util.spec_from_file_location("check_intake", SCRIPT)
ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)


def make(issue="#12 (https://github.com/o/r/issues/12)", kind="결함",
         stages="spec, architect, build, verify, ship (design 건너뜀: 화면 변경 없음)", risk="없음"):
    return f"""# 로그인 시도 제한

이슈: {issue}
종류: {kind}
단계: {stages}
위험: {risk}
상태: 초안

## 요구

| 번호 | 요구 | 결정 | 이유 |
|---|---|---|---|
"""


class CheckSpecTest(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(ci.check_spec(make())[0], ci.DONE)

    def test_local_request(self):
        self.assertEqual(ci.check_spec(make(issue="없음 (로컬 요청)"))[0], ci.DONE)

    def test_missing_head_line(self):
        for key in ci.HEAD:
            with self.subTest(key=key):
                text = "\n".join(l for l in make().splitlines() if not l.startswith(key + ":"))
                self.assertEqual(ci.check_spec(text)[0], ci.INVALID)

    def test_head_lines_after_first_section_ignored(self):
        text = make().replace("종류: 결함\n", "") + "\n종류: 결함\n"
        self.assertEqual(ci.check_spec(text)[0], ci.INVALID)

    def test_bad_values(self):
        for kw in ({"issue": "12"}, {"kind": "버그"}, {"risk": ""},
                   {"stages": "spec, deploy, build, verify, ship"},
                   {"stages": "spec, build, architect, verify, ship"},
                   {"stages": "spec, spec, build, verify, ship"}):
            with self.subTest(kw=kw):
                self.assertEqual(ci.check_spec(make(**kw))[0], ci.INVALID)

    def test_required_stage_missing(self):
        code, msgs = ci.check_spec(make(stages="spec, design, architect, build, ship"))
        self.assertEqual(code, ci.INCOMPLETE)
        self.assertTrue(any("verify" in m for m in msgs))

    def test_skip_without_reason(self):
        self.assertEqual(ci.check_spec(make(stages="spec, architect, build, verify, ship"))[0], ci.INCOMPLETE)
        self.assertEqual(ci.check_spec(make(stages="spec, architect, build, verify, ship (design 건너뜀: )"))[0],
                         ci.INCOMPLETE)

    def test_architect_skip_only_for_chore(self):
        stages = "spec, build, verify, ship (design 건너뜀: 화면 없음; architect 건너뜀: 문서만 고침)"
        self.assertEqual(ci.check_spec(make(stages=stages))[0], ci.INCOMPLETE)
        self.assertEqual(ci.check_spec(make(kind="잡일", stages=stages))[0], ci.DONE)

    def test_all_stages(self):
        self.assertEqual(ci.check_spec(make(stages=", ".join(ci.ORDER)))[0], ci.DONE)

    def test_issue_number(self):
        self.assertEqual(ci.issue_number(make()), 12)
        self.assertIsNone(ci.issue_number(make(issue="없음 (로컬 요청)")))
        self.assertIsNone(ci.issue_number("# 기능\n\n상태: 초안\n"))


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "init")
        (self.repo / "docs" / "spec").mkdir(parents=True)
        self.spec = self.repo / "docs" / "spec" / "login-limit.md"
        self.spec.write_text(make(), encoding="utf-8")
        (self.repo / "docs" / "spec.md").write_text("# 앱\n\n## 기능\n\n- [로그인 시도 제한](spec/login-limit.md)\n",
                                                    encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self):
        return subprocess.run([sys.executable, str(SCRIPT), str(self.spec)], capture_output=True, text=True)

    def test_done_on_issue_branch(self):
        git(self.repo, "switch", "-q", "-c", "fix/12-login-limit")
        r = self.run_cli()
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_default_branch_incomplete(self):
        r = self.run_cli()
        self.assertEqual(r.returncode, 1)
        self.assertIn("기본 브랜치", r.stdout)

    def test_branch_without_issue_number(self):
        git(self.repo, "switch", "-q", "-c", "fix/123-login-limit")
        r = self.run_cli()
        self.assertEqual(r.returncode, 1)
        self.assertIn("이슈 번호 12", r.stdout)

    def test_local_request_branch_without_number(self):
        self.spec.write_text(make(issue="없음 (로컬 요청)"), encoding="utf-8")
        git(self.repo, "switch", "-q", "-c", "fix/login-limit")
        self.assertEqual(self.run_cli().returncode, 0)

    def test_missing_index_link(self):
        git(self.repo, "switch", "-q", "-c", "fix/12-login-limit")
        (self.repo / "docs" / "spec.md").write_text("# 앱\n", encoding="utf-8")
        r = self.run_cli()
        self.assertEqual(r.returncode, 1)
        self.assertIn("목차", r.stdout)

    def test_no_index_yet_is_first_feature(self):
        git(self.repo, "switch", "-q", "-c", "fix/12-login-limit")
        (self.repo / "docs" / "spec.md").unlink()
        self.assertEqual(self.run_cli().returncode, 0)

    def test_missing_file(self):
        r = subprocess.run([sys.executable, str(SCRIPT), str(self.repo / "없음.md")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
