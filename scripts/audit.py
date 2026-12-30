"""Verify that the full Git diff consists only of cataloged text substitutions."""
import json
from pathlib import Path
import subprocess
import sys

from tree_sitter import Language, Parser, Query, QueryCursor
import tree_sitter_rust

from localize import ROOT, PATH

RUST = Language(tree_sitter_rust.language())
PARSER = Parser(RUST)
QUERY = Query(RUST, "[(string_literal) (doc_comment)] @text")


def spans(data):
    tree = PARSER.parse(data)
    nodes = QueryCursor(QUERY).captures(tree.root_node).get("text", [])
    return sorted((node.start_byte, node.end_byte, node.type) for node in nodes)


def verify(before, after, words):
    old = spans(before)
    new = spans(after)
    if len(old) != len(new):
        raise ValueError("Rust text token count changed")
    x = y = count = 0
    for (a, b, kind), (c, d, new_kind) in zip(old, new):
        if kind != new_kind or before[x:a] != after[y:c]:
            raise ValueError(f"non-text diff near byte {a}")
        left, right = before[a:b], after[c:d]
        if left != right:
            if kind == "string_literal":
                en = json.loads(left)
                expected = json.dumps(words[en], ensure_ascii=False).encode()
            else:
                en = left.decode().strip()
                expected = left.replace(en.encode(), words[en].encode(), 1)
            if right != expected:
                raise ValueError(f"unexpected translation near byte {a}")
            count += 1
        x, y = b, d
    if before[x:] != after[y:]:
        raise ValueError("unexpected trailing change")
    return count


def audit(root, report):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root)

    files = git("diff", "--name-only", "-z", "HEAD").decode().split("\0")[:-1]
    words = json.loads((ROOT / "locales/zh-CN.json").read_bytes())
    count = 0
    for name in files:
        if not PATH.fullmatch(name):
            raise ValueError(f"out-of-scope file: {name}")
        try:
            count += verify(git("show", "HEAD:" + name), (root / name).read_bytes(), words)
        except Exception as error:
            raise ValueError(f"{name}: {error}") from error
    if count != report["matched"] or len(files) != report["files"]:
        raise ValueError(f"report mismatch: verified {count} tokens in {len(files)} files")
    print(f"Rust syntax audit: {count} translated tokens across {len(files)} files")


if __name__ == "__main__":
    audit(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_bytes()))
