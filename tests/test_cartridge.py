"""scripts/cartridge.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "cartridge.py"
spec = importlib.util.spec_from_file_location("cartridge", SCRIPT)
cg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cg)


class Fixture:
    """가짜 플러그인 폴더와 서비스 저장소를 만든다."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.plugin = base / "plugin"
        self.repo = base / "repo"
        (self.plugin / "cartridges" / "spec" / "default").mkdir(parents=True)
        (self.plugin / "cartridges" / "spec" / "default" / "procedure.md").write_text("x")
        (self.plugin / "cartridges" / "spec" / "lean").mkdir(parents=True)
        (self.plugin / "cartridges" / "spec" / "lean" / "procedure.md").write_text("x")
        (self.plugin / "cartridges" / "design" / "default").mkdir(parents=True)
        (self.plugin / "cartridges" / "design" / "default" / "procedure.md").write_text("x")
        (self.plugin / "adapters").mkdir()
        (self.plugin / "adapters" / "impeccable.md").write_text("# x\n\n- 슬롯: design\n")
        self.repo.mkdir()
        self.private = base / "private"
        (self.private / "deploy" / "viola").mkdir(parents=True)
        (self.private / "deploy" / "viola" / "procedure.md").write_text("x")
        (self.plugin / "cartridges" / "deploy" / "default").mkdir(parents=True)
        (self.plugin / "cartridges" / "deploy" / "default" / "procedure.md").write_text("x")

    def config(self, text):
        (self.repo / ".a2z").mkdir(exist_ok=True)
        (self.repo / ".a2z" / "cartridges.yml").write_text(text)

    def pick(self, slot, override=None):
        return cg.resolve(slot, self.repo, self.plugin, override, private=self.private)


class CartridgeTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()

    def tearDown(self):
        self.f.tmp.cleanup()

    def test_no_config_uses_default(self):
        r = self.f.pick("spec")
        self.assertEqual((r["cartridge"], r["kind"]), ("default", "builtin"))
        self.assertTrue(r["path"].endswith("cartridges/spec/default/procedure.md"))

    def test_missing_slot_in_config_uses_default(self):
        self.f.config("design: impeccable\n")
        self.assertEqual(self.f.pick("spec")["cartridge"], "default")

    def test_config_builtin_alternative(self):
        self.f.config("# 주석\n\nspec: lean   # 짧은 인터뷰\n")
        r = self.f.pick("spec")
        self.assertEqual((r["cartridge"], r["kind"]), ("lean", "builtin"))

    def test_config_adapter(self):
        self.f.config("design: impeccable\n")
        r = self.f.pick("design")
        self.assertEqual((r["cartridge"], r["kind"]), ("impeccable", "adapter"))
        self.assertTrue(r["path"].endswith("adapters/impeccable.md"))

    def test_override_wins(self):
        self.f.config("spec: lean\n")
        self.assertEqual(self.f.pick("spec", "default")["cartridge"], "default")

    def test_unknown_cartridge(self):
        self.f.config("spec: nothing\n")
        with self.assertRaises(cg.CartridgeError):
            self.f.pick("spec")

    def test_unknown_slot(self):
        with self.assertRaises(cg.CartridgeError):
            self.f.pick("nope")

    def test_bad_line(self):
        self.f.config("spec lean\n")
        with self.assertRaises(cg.CartridgeError):
            self.f.pick("spec")

    def test_private_cartridge(self):
        self.f.config("deploy: viola\n")
        r = self.f.pick("deploy")
        self.assertEqual((r["cartridge"], r["kind"], r["configured"]), ("viola", "private", True))

    def test_configured_flag(self):
        self.assertFalse(self.f.pick("deploy")["configured"])
        self.f.config("deploy: default\n")
        self.assertTrue(self.f.pick("deploy")["configured"])

    def test_private_slot_only(self):
        (self.f.private / "lab" / "x").mkdir(parents=True)
        (self.f.private / "lab" / "x" / "procedure.md").write_text("x")
        self.assertEqual(self.f.pick("lab", "x")["kind"], "private")

    def test_list_choices(self):
        names = [c["cartridge"] for c in cg.choices("deploy", self.f.plugin, private=self.f.private)]
        self.assertEqual(names, ["default", "viola"])

    def test_adapter_only_for_its_slot(self):
        with self.assertRaises(cg.CartridgeError):
            self.f.pick("spec", "impeccable")

    def test_cli_on_real_plugin(self):
        with tempfile.TemporaryDirectory() as repo:
            r = subprocess.run([sys.executable, str(SCRIPT), "architect", "--repo", repo],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(json.loads(r.stdout)["cartridge"], "default")

    def test_cli_error_exit(self):
        with tempfile.TemporaryDirectory() as repo:
            r = subprocess.run([sys.executable, str(SCRIPT), "architect", "--repo", repo,
                                "--cartridge", "nothing"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
