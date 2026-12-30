from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import localize as loc
import resolve


class CatalogTests(unittest.TestCase):
    def test_catalog_has_only_known_ui_sites(self):
        sites = json.loads((loc.ROOT / "locales/sites.json").read_bytes())
        words = json.loads((loc.ROOT / "locales/zh-CN.json").read_bytes())
        used = set()
        for name, items in sites.items():
            slots = set()
            for number, column, key, kind, en in items:
                self.assertTrue(loc.allowed(name, kind, en), (name, number))
                self.assertTrue(loc.compatible(en, words[en]), en)
                self.assertRegex(key, "^[a-f0-9]{32}$")
                self.assertNotIn((key, column), slots)
                slots.add((key, column))
                used.add(en)
        self.assertEqual(used, set(words))
        self.assertTrue(loc.REQUIRED <= {row[-1] for row in sites[loc.MENU]})
        self.assertEqual(words["Open…"], "打开…")
        self.assertEqual(words["File"], "文件")

    def test_placeholders_and_links(self):
        self.assertTrue(loc.compatible("Search {name} ({})", "搜索 {name}（{}）"))
        for en, zh in [
                ("Save {}", "保存"), ("{x} {y}", "{y} {x}"),
                ("Use `cmd`", "使用 `run`"),
                ("See https://zed.dev", "见 https://example.org"),
                ("New", "新建\nlet a = 1"), ("New", "新建\u202e")]:
            self.assertFalse(loc.compatible(en, zh))

    def test_protected_sites(self):
        for path in ("../x", "crates/zed/src/../foo.rs", "crates/paths/src/paths.rs",
                     "crates/auto_update/src/auto_update.rs", "crates/zed/Cargo.toml",
                     "crates/client/src/telemetry.rs", "crates/remote/src/remote.rs"):
            self.assertFalse(loc.allowed(path, "label", "Open"))
        self.assertFalse(loc.allowed(loc.MENU, "menu", "Window"))
        self.assertFalse(loc.allowed(loc.MENU, "menu", "LLM Providers"))
        self.assertFalse(loc.allowed(loc.MENU, "identifier", "Save"))
        self.assertFalse(loc.allowed("crates/workspace/src/notifications.rs", "button", "Allow"))

    def test_prompt_button_roles_survive_localization(self):
        path = "crates/workspace/src/pane.rs"
        for label in ("Cancel", "OK", "cancel", "Ok"):
            self.assertFalse(loc.allowed(path, "prompt_answer", label))
            self.assertTrue(loc.allowed(path, "button", label))
        self.assertTrue(loc.allowed(path, "prompt_answer", "Save"))
        words = json.loads((loc.ROOT / "locales/zh-CN.json").read_bytes())
        sites = json.loads((loc.ROOT / "locales/sites.json").read_bytes())
        for entries in sites.values():
            for _, _, _, kind, en in entries:
                if kind == "prompt_answer":
                    self.assertNotIn(en.lower(), {"ok", "cancel"})
                    self.assertNotIn(words[en].lower(), {"ok", "cancel"})

    def test_docs_are_whole_comments_only(self):
        self.assertTrue(loc.check_span("  /// Find\n", 6, "action_description", "Find"))
        self.assertFalse(loc.check_span("  /// Find it", 6, "action_description", "Find"))
        self.assertFalse(loc.check_span("let x=Find;", 6, "action_description", "Find"))
        self.assertFalse(loc.check_span('b"Find"', 1, "label", "Find"))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root / loc.MENU
        self.path.parent.mkdir(parents=True)
        self.words = {text: f"翻译 {text}" for text in sorted(loc.REQUIRED)}
        self.lines = [f'    MenuItem::action("{en}", action),\n' for en in self.words]
        self.sites = {loc.MENU: [[i+1, line.index('"'), loc.anchor(self.lines, i), "menu_item", en]
                                 for i, (line, en) in enumerate(zip(self.lines, self.words))]}

    def test_relocates_after_insertions_but_preserves_other_text(self):
        extra = 'const CMD: &str = "Save";\n'
        self.lines.insert(1, extra)
        # The first line's context changed. That is a critical menu, so fail closed.
        self.path.write_text("".join(self.lines))
        with self.assertRaises(ValueError):
            loc.plan(self.root, self.sites, self.words)
        self.assertEqual(self.path.read_text(), "".join(self.lines))
        self.lines.pop(1)
        self.lines = ["// begin\n"] + self.lines + [extra]
        for i, row in enumerate(self.sites[loc.MENU]):
            row[2] = loc.anchor(self.lines, i + 1)
        self.path.write_text("// added later\n" + "".join(self.lines))
        output, report = loc.plan(self.root, self.sites, self.words)
        self.assertEqual(report["unmatched"], [])
        self.assertIn(extra, output[self.path].decode())
        self.assertIn('MenuItem::action("翻译 Save", action)', output[self.path].decode())

    def test_duplicate_context_is_never_guessed(self):
        self.path.write_text("".join(self.lines * 2))
        with self.assertRaises(ValueError):
            loc.plan(self.root, self.sites, self.words)

    def test_rejects_symlink(self):
        self.path.symlink_to(self.root / "missing.rs")
        with self.assertRaises(ValueError):
            loc.plan(self.root, self.sites, self.words)


class ReleaseTests(unittest.TestCase):
    def test_manual_input_is_not_a_branch_or_command(self):
        for target in ("master", "v1.33.0-pre", "v1.33.0\n", "v1;id"):
            with self.assertRaises(ValueError):
                resolve.resolve("workflow_dispatch", target, "owner/repo")

    @patch("resolve.query", side_effect=["v1.33.0", "0" * 40])
    def test_changed_reference_tag_stops(self, query):
        with self.assertRaises(ValueError):
            resolve.resolve("push", "", "owner/repo")

    @patch("resolve.query", side_effect=["v1.33.0", loc.COMMIT, "v1.33.0-zh.9"])
    def test_schedule_skips_already_released_version(self, query):
        self.assertEqual(resolve.resolve("schedule", "", "owner/repo")["build"], "false")

    @patch("resolve.query", side_effect=["v1.34.0", "a" * 40, "v1.33.0-zh.9"])
    def test_new_stable_version_triggers(self, query):
        self.assertEqual(resolve.resolve("schedule", "", "owner/repo")["build"], "true")


if __name__ == "__main__":
    unittest.main()
