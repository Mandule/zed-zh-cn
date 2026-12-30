"""Rebuild the base catalog from two data files. No third-party code is imported."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
from localize import MENU, ROOT, allowed, anchor, check_span, compatible, literal

OVERRIDES = {
    "View": "视图", "Go": "跳转", "Open…": "打开…", "Services": "服务",
    "Open Keymap": "打开快捷键设置", "Keymap": "快捷键", "Open Keymap File": "打开快捷键文件",
    "Open Default Key Bindings": "打开默认快捷键", "Open Recent…": "打开最近使用的项目…",
    "Open Remote…": "打开远程项目…", "Command Palette...": "命令面板…",
    "Save As…": "另存为…", "Go to File...": "跳转到文件…",
    "Go to Line/Column...": "跳转到行或列…", "File Bug Report...": "报告问题…",
    "Join the Team": "加入团队", "Reset All Zoom": "重置所有缩放",
    "Copy and Trim": "复制并去除首尾空白", "Request Feature...": "提出功能建议…",
    "Select Theme...": "选择主题…", "Select Icon Theme...": "选择图标主题…",
    "Toggle Left Dock": "显示或隐藏左侧面板", "Toggle Right Dock": "显示或隐藏右侧面板",
    "Toggle Bottom Dock": "显示或隐藏底部面板", "Toggle All Docks": "显示或隐藏所有面板",
}


def generate(source, data):
    manifest = json.loads((data / "manifest/ui-strings.json").read_bytes())
    translations = json.loads((data / "translations/zh-CN.json").read_bytes())
    translations.update(OVERRIDES)
    candidates = defaultdict(list)
    for en, row in manifest.items():
        if row["status"] != "accepted" or not compatible(en, translations.get(en)):
            continue
        for loc in row["occurrences"]:
            path, kind = loc["file"], loc["kind"]
            if allowed(path, kind, en):
                candidates[path].append((loc["line"], loc["start_byte"], loc["end_byte"], kind, en))
    data_bytes = (source / MENU).read_bytes()
    for en in ["Open…", "Services"]:
        token = literal(en, "menu_item").encode()
        if data_bytes.count(token) == 1:
            start = data_bytes.index(token)
            candidates[MENU].append((data_bytes[:start].count(b"\n")+1, start, start+len(token), "menu_item", en))
    words, sites = {}, {}
    for path in sorted(candidates):
        raw = (source / path).read_bytes()
        lines = raw.decode().splitlines(keepends=True)
        keys = [anchor(lines, i) for i in range(len(lines))]
        counts = Counter(keys)
        selections = []
        for number, start, end, kind, en in sorted(set(candidates[path])):
            key = keys[number-1]
            if counts[key] != 1 or raw[start:end] != literal(en, kind).encode():
                continue
            col = len(raw[raw.rfind(b"\n", 0, start)+1:start].decode())
            if not check_span(lines[number-1], col, kind, en):
                continue
            words[en] = translations[en]
            selections.append([number, col, key, kind, en])
        if selections:
            sites[path] = selections
    dest = ROOT / "locales"
    (dest / "zh-CN.json").write_text(json.dumps(words, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    entries = []
    for path, records in sites.items():
        body = ",\n".join("    "+json.dumps(row, ensure_ascii=False) for row in records)
        entries.append("  "+json.dumps(path)+": [\n"+body+"\n  ]")
    (dest / "sites.json").write_text("{\n"+",\n".join(entries)+"\n}\n", encoding="utf-8")
    print(f"{len(words)} translations, {len(sites)} files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    generate(args.source, args.data)
