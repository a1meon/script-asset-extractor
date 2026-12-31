import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import save_list


def table(title, head, *rows):
    return "\n".join([f"## {title}", "", "|" + "|".join(head) + "|", "|" + "---|" * len(head), *("| " + " | ".join(r) + " |" for r in rows), ""])


ROLE = ["资产编号", "角色名称", "资产版本", "出现场次"]
SCENE = ["资产编号", "场景名称", "出现场次", "时间/天气"]
PROP = ["资产编号", "道具名称", "出现场次"]
FIRST = "\n".join([
    table("角色资产大纲", ROLE, ["C01-V1", "沈知微（知微、沈总监）", "归家版", "1-1，1-2"], ["C01-V2", "沈知微（知微、沈总监）", "礼服版", "第1集片头；1-3 至 1-5"]),
    table("场景资产大纲", SCENE, ["S01-V1", "客厅（含玄关）", "1-1", "夜"], ["S01-V2", "客厅（含玄关）", "1-6", "日"], ["S02-V1", "楼梯间", "1-4", "日"]),
    table("道具资产大纲", PROP, ["P01", "黑色轿车（外观）", "1-9、1－10"]),
    "## 待确认", "", "| 内容 | 拿不准的地方 |", "|---|---|", "| a | b |"])


class SaveList(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = Path(folder.name).resolve() / "20260101_短剧_长街灯火"
        (self.project / "资产").mkdir(parents=True)
        (self.project / "剧本").mkdir()
        (self.project / "剧本" / "第一集.md").write_text("x")

    def save(self, text, place=None, *more):
        file = self.project / "提取结果.md"
        file.write_text(text, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            save_list.main([str(file), str(place or self.project), *more])
        self.said = out.getvalue()
        data = json.loads((self.project / "资产" / save_list.NAME).read_text(encoding="utf-8"))
        return {(x["name"], x["look"]): x for x in data["assets"]}

    def test_first_save(self):
        got = self.save(FIRST, self.project / "剧本" / "第一集.md")
        self.assertEqual(got[("沈知微", "归家版")]["aliases"], ["知微", "沈总监"])
        self.assertEqual(got[("沈知微", "礼服版")]["usage"], ["第1集片头", "1-3", "1-4", "1-5"])
        self.assertEqual(got[("客厅", "夜")]["aliases"], ["玄关"])
        self.assertEqual(got[("楼梯间", "")]["usage"], ["1-4"])
        self.assertEqual((got[("黑色轿车", "")]["aliases"], got[("黑色轿车", "")]["usage"]), ([], ["1-9", "1-10"]))

    def test_next_episode_adds(self):
        self.save(FIRST)
        got = self.save("\n".join([
            table("角色资产大纲", ROLE, ["C01-V3", "知微", "校服版", "2-1"]),
            table(save_list.HAVE, ["类别", "剧本里的名称", "已有资产", "造型", "出现场次"], ["角色", "沈总监", "沈知微", "礼服版", "2-2"], ["场景", "消防通道", "楼梯间", "", "2-3"])]))
        self.assertEqual(got[("沈知微", "校服版")]["usage"], ["2-1"])
        self.assertEqual(got[("沈知微", "礼服版")]["usage"][-1], "2-2")
        self.assertEqual((got[("楼梯间", "")]["usage"], got[("楼梯间", "")]["aliases"]), (["1-4", "2-3"], ["消防通道"]))
        self.assertIn(("黑色轿车", ""), got)

    def test_redo_replaces_only_that_episode_and_kind(self):
        self.save(FIRST)
        self.save(table("道具资产大纲", PROP, ["P01", "黑色轿车", "2-1"]))
        got = self.save(table("道具资产大纲", PROP, ["P01", "黑色轿车", "1-9"], ["P02", "铜钥匙", "1-2"]), None, "--redo", "1")
        self.assertEqual(got[("黑色轿车", "")]["usage"], ["1-9", "2-1"])
        self.assertIn(("沈知微", "归家版"), got)
        got = self.save(table("道具资产大纲", PROP, ["P01", "黑色轿车", "1-9"]), None, "--redo", "1")
        self.assertNotIn(("铜钥匙", ""), got)

    def test_repeated_numbers_are_reported(self):
        self.save(FIRST)
        self.save(table("道具资产大纲", PROP, ["P01", "铜钥匙", "2-1"]))
        self.assertIn("编号重复：P01", self.said)

    def test_refuses_what_it_cannot_read(self):
        for text in (table("道具资产大纲", PROP, ["P01", "钥匙", ""]), table("道具资产大纲", PROP, ["P01", "钥匙", "多次"]), table("道具资产大纲", PROP[:2], ["P01", "钥匙"]), "没有表"):
            with self.assertRaises(SystemExit):
                self.save(text)
        self.assertFalse((self.project / "资产" / save_list.NAME).exists())
        (self.project / "资产" / save_list.NAME).write_text("{坏的")
        with self.assertRaises(SystemExit):
            self.save(FIRST)
        self.assertEqual((self.project / "资产" / save_list.NAME).read_text(), "{坏的")

    def test_no_asset_folder(self):
        bare = self.project.parent / "新剧"
        bare.mkdir()
        with self.assertRaises(SystemExit):
            save_list.locate(bare)
        self.assertEqual(save_list.locate(bare, True), bare / "资产")


if __name__ == "__main__":
    unittest.main()
