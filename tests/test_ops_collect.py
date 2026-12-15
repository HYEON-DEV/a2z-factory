"""scripts/ops-collect.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "ops-collect.py"
spec = importlib.util.spec_from_file_location("ops_collect", SCRIPT)
oc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oc)

RUNBOOK = """# 운영

## 배포
`x`

## 관측

- 웹: `echo ok`
- DB: `echo down >&2; exit 3`
- 오류 로그: `true`

## 롤백
`y`
"""


class OpsCollectTest(unittest.TestCase):
    def test_sources(self):
        self.assertEqual([s for s, _ in oc.sources(RUNBOOK)], ["웹", "DB", "오류 로그"])

    def test_run(self):
        with tempfile.TemporaryDirectory() as d:
            res = oc.collect(RUNBOOK, d)
        by = {r["source"]: r for r in res}
        self.assertEqual(by["웹"]["exit"], 0)
        self.assertEqual(by["DB"]["exit"], 3)
        self.assertIn("down", by["DB"]["tail"])

    def test_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            res = oc.collect("## 관측\n\n- 느림: `sleep 5`\n", d, timeout=1)
        self.assertEqual(res[0]["exit"], 124)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            repo = pathlib.Path(d)
            (repo / "docs").mkdir()
            (repo / "docs" / "runbook.md").write_text(RUNBOOK)
            r = subprocess.run([sys.executable, str(SCRIPT), "--repo", d, "--json"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertEqual(len(json.loads(r.stdout)), 3)
            (repo / "docs" / "runbook.md").write_text(RUNBOOK.replace("exit 3", "exit 0"))
            r = subprocess.run([sys.executable, str(SCRIPT), "--repo", d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            self.assertIn("| 웹 | 정상 |", r.stdout)

    def test_no_observe_section(self):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "docs").mkdir()
            (pathlib.Path(d) / "docs" / "runbook.md").write_text("# x\n")
            r = subprocess.run([sys.executable, str(SCRIPT), "--repo", d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
