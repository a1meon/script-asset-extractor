# 剧本资产提取

让智能体通读剧本，列出需要做图的**角色造型、场景、道具**，输出三张固定字段的表格。适合 AI 短剧、漫剧、电影的前期准备。

重点解决两件事：该做的不漏，同一样东西不重复做。

## 安装

对 Claude Code 或 Codex 说：

```text
帮我安装这个 skill：https://github.com/a1meon/script-asset-extractor
```

也可以自己装。Claude Code：

```bash
git clone https://github.com/a1meon/script-asset-extractor.git ~/.claude/skills/script-asset-extractor
```

Codex：

```bash
git clone https://github.com/a1meon/script-asset-extractor.git ~/.codex/skills/script-asset-extractor
```

装好后新开一个对话。

## 使用

把剧本发给智能体，或告诉它文件在哪：

```text
提取这个剧本的资产
```

```text
只提取第 5 集新增的资产，已有的在这个文件夹里：……
```

## 每样东西归到哪里

| 情况 | 去处 |
|---|---|
| 只在台词里提到，没有画面 | 不提取 |
| 穿戴在身上，没有单独的戏 | 人物造型 |
| 固定在场景里，没有离开原位，带文字也一样 | 场景 |
| 能移动，而且换个样子观众会发现 | 单独做道具 |
| 其余用一下就过的 | 提示词里写一句 |

表格后面附两张清单：「没有单独做图的物品」写明去处和原因，「待确认」列出需要人决定的地方。

完整规则：[道具](references/prop-rules.md)、[场景](references/scene-rules.md)、[人物](references/character-rules.md)、[长剧本和多版本](references/long-script-and-scope.md)。

## 第几集第几场

三张表都有「出现场次」，写清每样资产用在哪几场，如 `1-1，1-2，2-4`。

剧本在项目文件夹里时，会同时在项目的「资产」文件夹存一份 `资产清单.json`。做好的图按清单里的名称命名放进去，支持它的工具（如轻图）就能认出是哪一项，自动记上场次，也能看到还缺哪些图。格式：

```json
{"version": 1, "assets": [
  {"kind": "role", "name": "沈知微", "look": "礼服版", "aliases": ["知微"], "usage": ["1-3", "1-4"], "id": "C01-V2"}
]}
```

`kind` 是 role（角色）、scene（场景）、prop（道具）。

## 更新

对智能体说：

```text
更新资产提取 skill
```

或在 skill 文件夹里运行：

```bash
python3 scripts/update_skill.py apply
```

旧版会移到 `skill-backups`，不会删除。更新内容见 [CHANGELOG.md](CHANGELOG.md)。
