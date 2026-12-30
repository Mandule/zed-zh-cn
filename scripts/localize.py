"""Apply reviewed translations to exact Rust string literals and doc lines only."""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
BASE = "1.33.0"
COMMIT = "3b41dc26161f439597e42a189131869c46775d8c"
MENU = "crates/zed/src/zed/app_menus.rs"
REQUIRED = {"File", "Edit", "View", "Go", "Selection", "Run", "Help", "Save", "Open Settings"}
# GPUI registers NSApp.windowsMenu by its English name. Settings UI uses a
# literal comparison to detect the language model providers subpage.
PROTECTED = {"LLM Providers", "Zed"}
DOCS = {"action_description", "rust_doc_comment"}
KINDS = set("""
menu menu_item label tooltip tooltip_meta setting_title setting_description
settings_page_title settings_section_header settings_subpage_title
settings_subpage_description settings_page_description settings_subpage_breadcrumb
setting_placeholder setting_checkbox_label settings_list_section_title
settings_action_title settings_action_description settings_action_button
settings_form_validation switch_description switch_label dropdown_label
button button_label toggle_button headline child_text accessibility_label
context_menu_entry context_menu_action context_menu_header context_menu_submenu
placeholder toast notification prompt_message prompt_detail prompt_answer
empty_state tab_title tab_tooltip panel_tooltip modal_header status_label
error_prompt callout_description callout_title toast_action notification_title
notification_message list_bullet_item icon_label picker_action picker_separator
picker_prompt picker_option section_header table_header status_message status_toast
git_section_title git_remote_toast project_panel_undo_error prediction_trigger_label
loading_label outline_external_file_label project_picker_header agent_thread_title
debugger_memory_width branch_filter_label edit_prediction_popover
inline_description extension_provides_label sandbox_status_group
sandbox_status_message sandbox_status_section tool_permissions_summary
tool_permission_rule_section_title tool_permission_rule_section_description
tool_permission_regex_explanation documentation_aside workspace_error_message
workspace_error_action message_header input_error git_worktree_picker_label
remote_server_action keybinding_hint_suffix settings_file_label
""".split()) | DOCS
PATH = re.compile(r"crates/([a-z0-9_]+)/src/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.rs")
EXCLUDED = set("""
auto_update auto_update_helper release_channel paths telemetry client
language_models language_model agent agent_servers acp_thread acp_tools
anthropic bedrock openai_subscribed x_ai_subscribed http_client
remote remote_server remote_connection git project extension_host
""".split())
# Preserve Rust format arguments in order, Markdown code, links and shortcuts.
TOKENS = re.compile(r"\{\{|\}\}|\{[^{}]*\}|[{}]|\x60[^\x60]+\x60|https?://[^\s)\]]+|\$[A-Za-z_][A-Za-z_0-9]*")


def allowed(path, kind, source):
    match = PATH.fullmatch(path)
    if not match or match[1] in EXCLUDED or kind not in KINDS:
        return False
    # GPUI converts these strings into typed buttons before assigning the
    # Escape key and initial focus. Zed's custom prompt also checks "Cancel".
    if kind == "prompt_answer" and source.lower() in {"cancel", "ok"}:
        return False
    if path == MENU and source == "Window":
        return False
    if path == "crates/workspace/src/notifications.rs" and source in {"Allow", "Deny"}:
        return False
    if match[1] == "settings_content" and kind not in DOCS:
        return False
    return bool(source.strip()) and source not in PROTECTED


def compatible(en, zh):
    return (isinstance(zh, str) and bool(zh.strip()) and en != zh
            and not re.search(r"[\x00-\x1f\x7f\u2028\u2029\u202a-\u202e\u2066-\u2069]", en + zh)
            and TOKENS.findall(en) == TOKENS.findall(zh))


def literal(text, kind):
    if kind in DOCS:
        return text
    # JSON's representation is also a Rust literal for printable text.
    return json.dumps(text, ensure_ascii=False)


def anchor(lines, index):
    context = "".join(lines[max(index - 1, 0):index + 2])
    return sha256(context.encode()).hexdigest()[:32]


def check_span(line, column, kind, en):
    old = literal(en, kind)
    if column < 0 or not line.startswith(old, column):
        return False
    if kind in DOCS:
        return (re.fullmatch(r"[ \t]*///[ \t]*", line[:column]) is not None
                and not line[column + len(old):].strip())
    return not line[:column].endswith(("#", "b", "r", "\\"))


def plan(root, sites, words):
    root = root.resolve()
    changes, missed, menus = {}, [], set()
    total = 0
    for relative, records in sites.items():
        for number, column, key, kind, en in records:
            if not allowed(relative, kind, en) or not compatible(en, words[en]):
                raise ValueError(f"invalid catalog entry: {relative}:{number} {en!r}")
        file = root / relative
        if file.resolve() != file:
            raise ValueError(f"symlink forbidden: {relative}")
        lines = file.read_bytes().decode().splitlines(keepends=True) if file.is_file() else []
        positions = defaultdict(list)
        needed = {row[2] for row in records}
        for i in range(len(lines)):
            key = anchor(lines, i)
            if key in needed:
                positions[key].append(i)
        edits = defaultdict(list)
        for number, column, key, kind, en in records:
            total += 1
            found = positions[key]
            if len(found) != 1:
                missed.append([relative, number, kind, en])
                continue
            i = found[0]
            if not check_span(lines[i], column, kind, en):
                raise ValueError(f"invalid source span: {relative}:{number}")
            end = column + len(literal(en, kind))
            edits[i].append((column, end, literal(words[en], kind)))
            if relative == MENU:
                menus.add(en)
        if edits:
            for i, spans in edits.items():
                limit = len(lines[i])
                for start, end, translated in sorted(spans, reverse=True):
                    if end > limit:
                        raise ValueError(f"overlapping edits: {relative}:{i + 1}")
                    lines[i] = lines[i][:start] + translated + lines[i][end:]
                    limit = start
            changes[file] = "".join(lines).encode()
    if REQUIRED - menus or not total or len(missed) > total * 0.15:
        raise ValueError(f"upstream changed: {len(missed)}/{total} unmatched, missing menus {sorted(REQUIRED-menus)}")
    return changes, {"matched": total - len(missed), "total": total, "files": len(changes), "unmatched": missed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--apply", action="store_true", help="write only after checking the entire plan")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    words = json.loads((ROOT / "locales/zh-CN.json").read_text(encoding="utf-8"))
    sites = json.loads((ROOT / "locales/sites.json").read_text(encoding="utf-8"))
    changes, report = plan(args.source, sites, words)
    version_text = (args.source / "crates/zed/Cargo.toml").read_text(encoding="utf-8")
    version = re.search(r'^version = "([0-9.]+)"', version_text, re.M)[1]
    report["version"] = version
    if args.report:
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Zed {version}: {report['matched']}/{report['total']} sites, {len(changes)} source files")
    if version == BASE and report["unmatched"]:
        raise ValueError("reference version must match every site")
    if args.apply:
        for file, contents in changes.items():
            file.write_bytes(contents)


if __name__ == "__main__":
    main()
