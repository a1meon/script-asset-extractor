import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import update_skill as update


class Update(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.lines = []

    def installed(self, where, version="1.0"):
        folder = self.home / where / update.NAME
        update.copy_skill(ROOT, folder)
        (folder / "VERSION").write_text(version)
        (folder / "mine.txt").write_text("自己加的")
        return folder

    def run_it(self, command, folder, fetch=lambda _into: ROOT):
        update.run(command, folder, fetch, self.lines.append)
        return "\n".join(self.lines)

    def test_check_changes_nothing(self):
        folder = self.installed("skills")
        self.assertIn("有新版本", self.run_it("check", folder))
        self.assertEqual(update.version_of(folder), "1.0")

    def test_apply_keeps_the_old_one(self):
        folder = self.installed("skills")
        self.assertIn("已更新到", self.run_it("apply", folder))
        self.assertEqual(update.version_of(folder), update.version_of(ROOT))
        self.assertFalse((folder / "tests").exists())
        self.assertEqual([path.name for path in (self.home / "skills").iterdir()], [update.NAME])
        old = next((self.home / "skill-backups").iterdir())
        self.assertEqual((old / "mine.txt").read_text(), "自己加的")

    def test_latest_is_left_alone(self):
        folder = self.installed("skills", "99.0")
        self.assertIn("已是最新版", self.run_it("apply", folder))
        self.assertFalse((self.home / "skill-backups").exists())

    def test_account_copy_is_packed_not_changed(self):
        folder = self.installed("skills/synced/someone")
        text = self.run_it("apply", folder)
        self.assertEqual(update.version_of(folder), "1.0")
        plugin = Path(re.search(r"插件文件夹：(.+)", text).group(1))
        made = json.loads((plugin / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual((made["name"], made["version"].count(".")), (update.NAME, 2))
        self.assertTrue((plugin / "skills" / update.NAME / "references/prop-rules.md").is_file())
        archive = zipfile.ZipFile(re.search(r"zip：(.+)", text).group(1))
        self.assertIn(f"{update.NAME}/SKILL.md", archive.namelist())

    def test_broken_download_changes_nothing(self):
        folder, empty = self.installed("skills"), self.home / "empty"
        empty.mkdir()
        with self.assertRaises(update.Stop):
            self.run_it("apply", folder, lambda _into: empty)
        self.assertEqual(update.version_of(folder), "1.0")

    def test_versions(self):
        self.assertGreater(update.number("1.10"), update.number("1.9"))
        self.assertEqual(update.version_of(ROOT), re.search(r"(?m)^## (.+)$", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")).group(1))


class Rules(unittest.TestCase):
    def test_tables_and_links(self):
        for file in [ROOT / "SKILL.md", ROOT / "README.md", *(ROOT / "references").glob("*.md")]:
            text = file.read_text(encoding="utf-8")
            for table in re.findall(r"(?:^\|.*\n)+", text, re.M):
                self.assertEqual(len({len(re.findall(r"(?<!\\)\|", row)) for row in table.strip().split("\n")}), 1, (file.name, table[:60]))
            for link in re.findall(r"`(references/[\w-]+\.md|scripts/[\w-]+\.py)", text):
                self.assertTrue((ROOT / link).is_file(), link)


if __name__ == "__main__":
    unittest.main()
