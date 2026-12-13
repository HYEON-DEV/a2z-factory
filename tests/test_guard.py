"""scripts/guard.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "guard.py"
spec = importlib.util.spec_from_file_location("guard", SCRIPT)
gd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gd)

RISKY = [
    "kubectl delete pod web-1",
    "kubectl -n prod apply -f deploy.yaml",
    "helm upgrade web ./chart",
    "terraform destroy",
    "terraform apply -auto-approve",
    "git push --force origin main",
    "git push -f",
    "git push origin --delete feat/x",
    "git push origin :old",
    "git reset --hard HEAD~3",
    "gh pr merge 12 --squash",
    "gh repo delete HYEON-DEV/x --yes",
    "rm -rf build",
    "rm -r docs",
    "docker compose down -v",
    "docker volume rm data",
    "docker system prune -af",
    "vercel --prod",
    "fly deploy",
    "flyctl deploy",
    "railway up",
    "wrangler deploy",
    "firebase deploy",
    "gcloud run deploy web --source .",
    "psql -c 'DROP TABLE todo'",
    "psql $DB -c \"delete from todo\"",
    "mysql -e 'TRUNCATE t'",
    "sqlite3 app.db 'ALTER TABLE t ADD x int'",
    "./gradlew flywayMigrate",
    "npx prisma migrate deploy",
    "npx prisma db push --force-reset",
    "cd app && kubectl delete ns web",
    "echo hi; terraform destroy",
    "sudo rm -rf /var/lib/app",
    "FOO=1 fly deploy",
]

SAFE = [
    "git status",
    "git push origin feat/ship",
    "git commit -m 'kubectl delete 설명 추가'",
    "echo \"DROP TABLE 은 위험\"",
    "ls -la  # rm -rf /",
    "kubectl get pods",
    "kubectl logs web-1",
    "helm list",
    "terraform plan",
    "rm notes.txt",
    "docker compose down",
    "docker compose up -d",
    "psql -c 'select 1'",
    "gh pr create --title x --body y",
    "gh pr view 12",
    "python3 -m unittest",
    "grep -r 'rm -rf' .",
]


class GuardTest(unittest.TestCase):
    def test_risky(self):
        for c in RISKY:
            with self.subTest(c=c):
                self.assertIsNotNone(gd.reason(c), c)

    def test_safe(self):
        for c in SAFE:
            with self.subTest(c=c):
                self.assertIsNone(gd.reason(c), c)

    def run_hook(self, cmd):
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}})
        return subprocess.run([sys.executable, str(SCRIPT)], input=payload, capture_output=True, text=True)

    def test_hook_asks(self):
        r = self.run_hook("kubectl delete pod web-1")
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("kubectl", out["permissionDecisionReason"])

    def test_hook_silent_when_safe(self):
        r = self.run_hook("git status")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""))

    def test_hook_ignores_bad_input(self):
        r = subprocess.run([sys.executable, str(SCRIPT)], input="not json", capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""))


if __name__ == "__main__":
    unittest.main()
