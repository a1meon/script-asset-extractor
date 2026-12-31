#!/usr/bin/env python3
"""把提取出来的三张表存成项目资产文件夹里的 资产清单.json，做图和找图的工具靠它知道每样资产用在第几集第几场。

  python3 save_list.py 提取结果.md 位置               位置：项目文件夹、资产文件夹，或剧本文件本身（会往上找）
  python3 save_list.py 提取结果.md 位置 --redo 1,2    第 1、2 集重新提取过：这两集原来的场次作废，以这次为准
  python3 save_list.py 提取结果.md 位置 --create      项目文件夹里还没有「资产」文件夹时新建一个
  python3 save_list.py 提取结果.md --preview          只显示会存什么，不写文件

只增加和更新清单，不碰任何图片。以前几集的内容会保留，同名同造型的合并场次。
"""
import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

NAME = "资产清单.json"
TABLES = {"角色资产大纲": ("role", "角色名称"), "场景资产大纲": ("scene", "场景名称"), "道具资产大纲": ("prop", "道具名称")}
KINDS = {"角色": "role", "人物": "role", "人设": "role", "场景": "scene", "道具": "prop"}
LABELS = {"role": "角色", "scene": "场景", "prop": "道具"}
HAVE = "已有，不用再做"
CATEGORY = re.compile("角色|人物|人设|场景|道具|音色")
# 括号里说明范围的话，不是另一个叫法
NOT_NAMES = re.compile(r"^(外观|车外|内部|推测|成年|单只|一对|实物|待补|新|旧)$|推测|剧本|待")


def nfc(text):
    return unicodedata.normalize("NFC", str(text or "")).strip()


def key(text):
    return "".join(c for c in nfc(text).lower() if c.isalnum())


def cells(line):
    line = re.sub(r"\|\s*$", "", re.sub(r"^\s*\|", "", line))
    return [nfc(c.replace("\\|", "|")) for c in re.split(r"(?<!\\)\|", line)]


def sections(text):
    """标题 → 表格各行（字典）"""
    found, title, head = {}, None, None
    for line in text.splitlines():
        if line.startswith("#"):
            title, head = nfc(line.lstrip("#")), None
        elif title and line.lstrip().startswith("|"):
            row = cells(line)
            if head is None:
                head = row
                found[title] = {"head": head, "rows": []}
            elif not all(re.fullmatch(r":?-+:?", c) for c in row):
                if len(row) != len(head):
                    raise SystemExit(f"「{title}」这一行的列数和表头对不上：{row[0]}")
                found[title]["rows"].append(dict(zip(head, row)))
    return found


def scenes(text):
    """1-1，1-2；1-9 至 1-11 → ["1-1", "1-2", "1-9", "1-10", "1-11"]"""
    text, out = re.sub(r"（[^）]*）|\([^)]*\)", "", nfc(text)), []
    text = re.sub(r"(\d+)\s*[-－–—]\s*(\d+)", r"\1-\2", text)
    for part in re.split(r"[，,、；;\n]+|<br\s*/?>", text):
        part = part.strip(" 。")
        span = re.fullmatch(r"(\d+)-(\d+)\s*(?:至|到|~|～)\s*(\d+)-(\d+)", part)
        if span:
            a, b, c, d = map(int, span.groups())
            if a != c or d < b or d - b > 60:
                raise SystemExit(f"场次「{part}」跨了集，请把每一场分开写")
            out += [f"{a}-{n}" for n in range(b, d + 1)]
        elif re.fullmatch(r"\d+-\d+", part):
            a, b = part.split("-")
            out.append(f"{int(a)}-{int(b)}")
        elif part and len(part) <= 16 and re.search(r"集|场|章|片头|片尾|序", part):
            out.append(part)
        elif part:
            raise SystemExit(f"看不懂的场次「{part}」。写成 1-1，1-2；没有集号的写第3场")
    return list(dict.fromkeys(out))


def split_name(text):
    """沈知微（知微、沈总监） → 沈知微, [知微, 沈总监]"""
    inside = re.findall(r"[（(]([^）)]*)[）)]", text)
    name = nfc(re.sub(r"[（(][^）)]*[）)]", "", text))
    others = [re.sub(r"^(?:含|即|又名|又叫|别称|别名|原名|小名)", "", nfc(x)) for part in inside for x in re.split(r"[、，,；;/／]", part)]
    return name, [x for x in dict.fromkeys(others) if len(x) >= 2 and x != name and not NOT_NAMES.search(x)]


def read_tables(text):
    found, out, kinds = sections(text), [], set()
    for title, (kind, column) in TABLES.items():
        table = found.get(title)
        if not table:
            continue
        missing = [c for c in ("资产编号", column, "出现场次") if c not in table["head"]]
        if missing:
            raise SystemExit(f"「{title}」缺少列：{'、'.join(missing)}")
        kinds.add(kind)
        versions = {}
        for row in table["rows"]:
            versions.setdefault(row["资产编号"].split("-V")[0], []).append(row)
        for row in table["rows"]:
            name, aliases = split_name(row[column])
            if not name:
                raise SystemExit(f"「{title}」有一行没有名称：{row['资产编号']}")
            look = row.get("资产版本", "") if kind == "role" else ""
            # 同一空间有几个状态时，用时间天气区分
            if kind == "scene" and len(versions[row["资产编号"].split("-V")[0]]) > 1:
                look = row.get("时间/天气", "")
            out.append({"kind": kind, "name": name, "look": look, "aliases": aliases, "usage": scenes(row["出现场次"]), "id": row["资产编号"].upper()})
            if not out[-1]["usage"]:
                raise SystemExit(f"「{row[column]}」没有写出现场次")
    for row in found.get(HAVE, {"rows": []})["rows"]:
        kind = KINDS.get(row.get("类别", ""))
        name, aliases = split_name(row.get("已有资产", ""))
        if not kind or not name:
            raise SystemExit(f"「{HAVE}」需要 类别、剧本里的名称、已有资产、造型、出现场次 五列")
        called, more = split_name(row.get("剧本里的名称", ""))
        aliases += [x for x in [called, *more] if x and x != name and x not in aliases]
        out.append({"kind": kind, "name": name, "look": row.get("造型", "").strip("—-/ "), "aliases": aliases, "usage": scenes(row.get("出现场次", "")), "id": "", "have": True})
    if not out:
        raise SystemExit("没有找到三张资产表。标题要写成「## 角色资产大纲」这样")
    return out, kinds


def locate(place, create=False):
    """项目文件夹、资产文件夹，或里面的任何文件"""
    start = Path(place).expanduser().resolve()
    if not start.exists():
        raise SystemExit(f"找不到这个位置：{start}")
    folder = start if start.is_dir() else start.parent
    for here in [folder, *folder.parents][:5]:
        if here == Path.home() or here.parent == here:
            break
        names = [x.name for x in here.iterdir() if x.is_dir()]
        if re.fullmatch("资产库?", nfc(here.name)) or len({m[0] for n in names if (m := CATEGORY.search(nfc(n)))}) >= 2:
            return here
        home = sorted(n for n in names if re.fullmatch("资产库?", nfc(n)))
        if home:
            return here / home[0]
    if create:
        (folder / "资产").mkdir()
        return folder / "资产"
    raise SystemExit("这里没有「资产」文件夹。确认是项目文件夹后，加 --create 新建一个")


def load(file):
    try:
        data = json.loads(file.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict) and isinstance(data.get("assets", []), list):
            return data
    except FileNotFoundError:
        return {}
    except ValueError:
        pass
    raise SystemExit(f"原来的清单读不懂，没有改动：{file}")


def episode(scene):
    match = re.match(r"第?(\d+)(?:-|集)", scene)
    return int(match[1]) if match else None


def order(scene):
    return tuple(int(n) for n in re.findall(r"\d+", scene)) or (9999,)


def merge(old, new, kinds=(), redo=()):
    out = []
    for item in old:
        item = dict(item)
        if redo and item.get("kind") in kinds:
            item["usage"] = [s for s in item.get("usage", []) if episode(s) not in redo]
            if not item["usage"]:
                item["gone"] = True
        out.append(item)

    def names(item):
        return {key(item["name"]), *map(key, item.get("aliases") or [])}

    added = changed = 0
    for item in new:
        item = dict(item)
        have = item.pop("have", False)
        same = [x for x in out if x.get("kind") == item["kind"] and (key(x["name"]) in names(item) or key(item["name"]) in names(x))]
        exact = [x for x in same if key(x.get("look")) == key(item["look"])]
        # 已有资产没写造型，而清单里只有一种，就是它
        hit = exact[0] if exact else same[0] if have and not item["look"] and len(same) == 1 else None
        if not hit:
            # 同一个角色在清单里用同一个名字
            if same:
                item["aliases"] = [x for x in dict.fromkeys([*item["aliases"], item["name"]]) if x != same[0]["name"]]
                item["name"] = same[0]["name"]
            out.append(item)
            added += 1
            continue
        before = json.dumps(hit, ensure_ascii=False, sort_keys=True)
        hit.pop("gone", None)
        hit["usage"] = sorted(dict.fromkeys([*hit.get("usage", []), *item["usage"]]), key=order)
        hit["aliases"] = [x for x in dict.fromkeys([*(hit.get("aliases") or []), *item["aliases"], item["name"]]) if x != hit["name"]]
        if item["id"] and (not hit.get("id") or redo):
            hit["id"] = item["id"]
        changed += json.dumps(hit, ensure_ascii=False, sort_keys=True) != before
    return [x for x in out if not x.get("gone")], added, changed


def clashes(assets):
    """编号在几集分开提取时会重复，重复的编号认不出是谁"""
    seen = {}
    for item in assets:
        if item.get("id"):
            seen.setdefault(item["id"], set()).add((item["kind"], item["name"], item.get("look")))
    return sorted(n for n, who in seen.items() if len(who) > 1)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("tables")
    p.add_argument("place", nargs="?")
    p.add_argument("--redo", default="")
    p.add_argument("--create", action="store_true")
    p.add_argument("--preview", action="store_true")
    o = p.parse_args(argv)
    new, kinds = read_tables(Path(o.tables).read_text(encoding="utf-8-sig"))
    if o.preview or not o.place:
        for x in new:
            print(LABELS[x["kind"]], x["name"], x["look"], "　".join(x["usage"]), sep="｜")
        return
    file = locate(o.place, o.create) / NAME
    data = load(file)
    redo = {int(n) for n in re.findall(r"\d+", o.redo)}
    assets, added, changed = merge(data.get("assets", []), new, kinds, redo)
    data = {"version": 1, **data, "updated": datetime.now().astimezone().isoformat(timespec="seconds"), "assets": assets}
    temp = file.with_name(f".{NAME}.{os.getpid()}.tmp")
    try:
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(temp, file)
    finally:
        temp.unlink(missing_ok=True)
    print(f"已存到 {file}\n新增 {added} 项，更新 {changed} 项，共 {len(assets)} 项")
    if clashes(assets):
        print("编号重复：" + "、".join(clashes(assets)) + "。接着原来的编号往下排，再存一次")


if __name__ == "__main__":
    main()
