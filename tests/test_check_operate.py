"""scripts/check-operate.py 테스트. 실행: python3 -m unittest discover -s tests"""
import datetime
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-operate.py"
spec = importlib.util.spec_from_file_location("check_operate", SCRIPT)
co = importlib.util.module_from_spec(spec)
spec.loader.exec_module(co)

TODAY = datetime.date(2026, 12, 14)


def runbook(drill="- 마지막 복구 연습: 2026-12-14, 결과: 성공, 행 수 3 = 3", drop=(), alert="- 방식: GitHub 이슈 (예약 실행 .github/workflows/ops-alert.yml)"):
    parts = {
        "관측": "- 웹: `curl -fsS http://127.0.0.1:8080/health`",
        "알림": alert,
        "장애 대응": "1. 나눈다\n\n```bash\ndocker compose logs --since 1h web\n```",
        "백업·복구": f"```bash\ndocker compose exec -T db pg_dump -U app app > backup.sql\n```\n\n{drill}",
    }
    return "# 운영\n\n" + "\n\n".join(f"## {k}\n\n{v}" for k, v in parts.items() if k not in drop) + "\n"


CLAUDE = "# 정산\n\n## 로깅\n\n- 인증·데이터 변경·외부 호출·실패에 남긴다\n"


class CheckOperateTest(unittest.TestCase):
    def code(self, rb, cl=CLAUDE):
        return co.check(rb, cl, today=TODAY)[0]

    def test_complete(self):
        self.assertEqual(self.code(runbook()), co.DONE)

    def test_missing_sections(self):
        for name in ("관측", "알림", "장애 대응", "백업·복구"):
            with self.subTest(name=name):
                self.assertEqual(self.code(runbook(drop=(name,))), co.INVALID)

    def test_alert_needs_method(self):
        self.assertEqual(self.code(runbook(alert="알림은 나중에")), co.INVALID)

    def test_drill_missing(self):
        self.assertEqual(self.code(runbook(drill="")), co.INVALID)

    def test_drill_failed(self):
        self.assertEqual(self.code(runbook(drill="- 마지막 복구 연습: 2026-12-14, 결과: 실패, 볼륨 없음")), co.INCOMPLETE)

    def test_drill_old(self):
        self.assertEqual(self.code(runbook(drill="- 마지막 복구 연습: 2026-08-01, 결과: 성공")), co.INCOMPLETE)

    def test_logging_rules(self):
        self.assertEqual(self.code(runbook(), "# 정산\n"), co.INVALID)
        self.assertEqual(self.code(runbook(), None), co.INVALID)

    def test_cli_none_deploy(self):
        with tempfile.TemporaryDirectory() as d:
            repo = pathlib.Path(d)
            (repo / ".a2z").mkdir()
            (repo / ".a2z" / "cartridges.yml").write_text("deploy: none\n")
            r = subprocess.run([sys.executable, str(SCRIPT), "--repo", d], capture_output=True, text=True)
            self.assertEqual(r.returncode, co.DONE)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            repo = pathlib.Path(d)
            (repo / "docs").mkdir()
            (repo / "docs" / "runbook.md").write_text(runbook(drill=f"- 마지막 복구 연습: {datetime.date.today()}, 결과: 성공"))
            (repo / "CLAUDE.md").write_text(CLAUDE)
            r = subprocess.run([sys.executable, str(SCRIPT), "--repo", d], capture_output=True, text=True)
            self.assertEqual(r.returncode, co.DONE, r.stdout)


if __name__ == "__main__":
    unittest.main()
