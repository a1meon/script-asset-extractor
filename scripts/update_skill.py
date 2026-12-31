#!/usr/bin/env python3
"""从 GitHub 检查并更新 script-asset-extractor skill。只在用户主动要求时运行。

  python3 update_skill.py check   只比较版本，不改文件
  python3 update_skill.py apply   有新版时更新

装在本机 skills 目录的，直接换成新版，旧版移到 skill-backups。
装在 Claude 账号里的（同步目录、插件目录），本机副本会被覆盖，
所以只准备好新版的插件文件夹和 zip，由用户存回账号。
"""
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

NAME = "script-asset-extractor"
REPO = f"a1meon/{NAME}"
HERE = Path(__file__).resolve().parent.parent
SKIP = {".git", ".github", ".gitignore", ".DS_Store", "__pycache__", "tests", "README.md"}


class Stop(Exception):
    pass


def number(text):
    return tuple(int(part) for part in re.findall(r"\d+", text))


def version_of(folder):
    file = folder / "VERSION"
    return file.read_text(encoding="utf-8").strip() if file.is_file() else "0"


def download(into):
    """把仓库取到 into，返回内容所在的文件夹。没有 git 也能用。"""
    try:
        with urllib.request.urlopen(f"https://codeload.github.com/{REPO}/zip/refs/heads/main", timeout=30) as answer:
            zipfile.ZipFile(io.BytesIO(answer.read())).extractall(into)
        return next(path for path in Path(into).iterdir() if path.is_dir())
    except Exception as first:
        target = Path(into) / "clone"
        try:
            done = subprocess.run(["git", "clone", "--depth", "1", "-q", f"https://github.com/{REPO}.git", str(target)],
                                  capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired):
            done = None
        if done is None or done.returncode:
            raise Stop(f"连不上 GitHub，没有改动任何文件：{first}")
        return target


def check_content(folder):
    skill = folder / "SKILL.md"
    if not skill.is_file() or not re.search(rf"^name: {NAME}\s*$", skill.read_text(encoding="utf-8"), re.M):
        raise Stop("下载的内容不完整，没有改动任何文件。")
    for rules in ("prop-rules.md", "scene-rules.md", "character-rules.md", "long-script-and-scope.md"):
        if not (folder / "references" / rules).is_file():
            raise Stop(f"下载的内容缺少 {rules}，没有改动任何文件。")


def notes(folder, since):
    """新版更新记录里，比 since 新的部分。"""
    file = folder / "CHANGELOG.md"
    if not file.is_file():
        return ""
    parts = re.split(r"(?m)^## ", file.read_text(encoding="utf-8"))[1:]
    return "\n".join("## " + part.strip() for part in parts if number(part.split("\n", 1)[0]) > number(since))


def in_account(folder):
    """从账号同步来的或作为插件安装的，不能在本机改。"""
    parts = folder.parts
    return "synced" in parts or "plugins" in parts or "rpm" in parts or folder.parent.name != "skills" \
        or (folder.parent.parent / ".claude-plugin").is_dir()


def copy_skill(source, target):
    shutil.copytree(source, target, ignore=lambda _folder, names: [name for name in names if name in SKIP])


def replace(new, current):
    """先把新版放好再换，中途失败时原来的还在。"""
    root = current.parent
    ready = root.parent / f".{NAME}-new"
    shutil.rmtree(ready, ignore_errors=True)
    copy_skill(new, ready)
    backups = root.parent / "skill-backups"
    backups.mkdir(exist_ok=True)
    old = backups / f"{NAME}-{version_of(current)}-{time.strftime('%Y%m%d-%H%M%S')}"
    current.rename(old)
    try:
        ready.rename(current)
    except OSError:
        old.rename(current)
        raise
    return old


def pack(new, into):
    """做成可以存回 Claude 账号的插件文件夹，以及可以手动上传的 zip。"""
    plugin = into / NAME
    copy_skill(new, plugin / "skills" / NAME)
    description = re.search(r"(?m)^description: (.+)$", (new / "SKILL.md").read_text(encoding="utf-8")).group(1)
    version = ".".join(str(part) for part in (number(version_of(new)) + (0, 0))[:3])
    (plugin / ".claude-plugin").mkdir()
    (plugin / ".claude-plugin" / "plugin.json").write_text(
        json.dumps({"name": NAME, "description": description, "version": version}, ensure_ascii=False, indent=2), encoding="utf-8")
    archive = shutil.make_archive(str(into / f"{NAME}-{version_of(new)}"), "zip", plugin / "skills", NAME)
    return plugin, Path(archive)


def run(command, current=HERE, fetch=download, out=print):
    with tempfile.TemporaryDirectory() as folder:
        new = fetch(folder)
        check_content(new)
        have, latest = version_of(current), version_of(new)
        out(f"本地版本：{have}（{current}）\n仓库版本：{latest}（github.com/{REPO}）")
        if number(latest) <= number(have):
            out("已是最新版，不用更新。")
            return
        changes = notes(new, have)
        if changes:
            out(changes)
        if command == "check":
            out("有新版本，运行 update_skill.py apply 更新。")
        elif in_account(current):
            plugin, archive = pack(new, Path(tempfile.mkdtemp(prefix=f"{NAME}-")))
            out(f"这份装在 Claude 账号里，需要存回账号才会生效。\n插件文件夹：{plugin}\n手动上传用的 zip：{archive}")
        else:
            out(f"已更新到 {latest}，新开对话后生效。\n旧版在：{replace(new, current)}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2 or sys.argv[1] not in ("check", "apply"):
        sys.exit(__doc__)
    try:
        run(sys.argv[1])
    except Stop as reason:
        sys.exit(str(reason))


if __name__ == "__main__":
    main()
