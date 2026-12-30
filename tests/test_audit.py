import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit import verify


class SyntaxTests(unittest.TestCase):
    original = b'/// Save\nfn a() { show("Save"); }\n'
    translated = '/// 保存\nfn a() { show("保存"); }\n'.encode()
    words = {"Save": "保存"}

    def test_only_catalog_text(self):
        self.assertEqual(verify(self.original, self.translated, self.words), 2)

    def test_code_change(self):
        for changed in [self.translated.replace(b"show", b"close"),
                        self.translated + b"fn b() {}",
                        self.translated.replace(b");", b"); f();")]:
            with self.assertRaises(ValueError):
                verify(self.original, changed, self.words)

    def test_non_catalog_literal(self):
        with self.assertRaises(ValueError):
            verify(self.original, self.translated.replace("保存".encode(), b"erase"), self.words)
