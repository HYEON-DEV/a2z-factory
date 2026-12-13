"""scripts/check-deploy.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-deploy.py"
spec = importlib.util.spec_from_file_location("check_deploy", SCRIPT)
cd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cd)

RUNBOOK = """# 정산 운영

## 배포

```bash
docker compose up -d --build
```

## 배포 후 확인

```bash
curl -fsS http://localhost:8080/health
```

## 롤백

```bash
git checkout <이전 태그> && docker compose up -d --build
```

## 관측

- 웹: `curl -fsS http://localhost:8080/health`
- DB: `docker compose exec -T db pg_isready -U app`
- 로그: `docker compose logs --since 24h web`
"""


class CheckDeployTest(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(cd.check_runbook(RUNBOOK)[0], cd.DONE)

    def test_missing_section(self):
        for name in ("배포", "배포 후 확인", "롤백", "관측"):
            with self.subTest(name=name):
                self.assertEqual(cd.check_runbook(RUNBOOK.replace(f"## {name}\n", "## 기타\n", 1))[0], cd.INVALID)

    def test_section_without_command(self):
        text = RUNBOOK.replace("```bash\ndocker compose up -d --build\n```", "사람이 알아서 올린다")
        self.assertEqual(cd.check_runbook(text)[0], cd.INVALID)

    def test_observe_needs_source_lines(self):
        text = RUNBOOK.split("## 관측")[0] + "## 관측\n\n```bash\ncurl x\n```\n"
        self.assertEqual(cd.check_runbook(text)[0], cd.INVALID)

    def test_observe_sources_parsed(self):
        self.assertEqual([s for s, _ in cd.observe_sources(RUNBOOK)], ["웹", "DB", "로그"])

    def test_no_runbook(self):
        self.assertEqual(cd.check_runbook(None)[0], cd.INVALID)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            repo = pathlib.Path(d)
            run = lambda: subprocess.run([sys.executable, str(SCRIPT), "--repo", str(repo)],
                                         capture_output=True, text=True)
            self.assertEqual(run().returncode, cd.INVALID)   # 배포 방식을 아직 안 정함
            (repo / ".a2z").mkdir()
            (repo / ".a2z" / "cartridges.yml").write_text("deploy: none\n")
            self.assertEqual(run().returncode, cd.DONE)       # 배포하지 않기로 정함
            (repo / ".a2z" / "cartridges.yml").write_text("deploy: local-compose\n")
            self.assertEqual(run().returncode, cd.INVALID)   # runbook 없음
            (repo / "docs").mkdir()
            (repo / "docs" / "runbook.md").write_text(RUNBOOK)
            self.assertEqual(run().returncode, cd.DONE)


if __name__ == "__main__":
    unittest.main()
