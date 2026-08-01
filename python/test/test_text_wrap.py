import os
import sys
import types
import unittest


sys.modules.setdefault("cairosvg", types.SimpleNamespace(svg2png=lambda **_: b""))
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from utils import TextUtils


class FixedWidthFont:
    size = 1

    def getname(self):
        return ("Fixed", "Regular")

    def getbbox(self, text):
        return (0, 0, len(text), 1)


class WrapTextTests(unittest.TestCase):
    def setUp(self):
        self.font = FixedWidthFont()

    def test_prefers_word_boundary(self):
        self.assertEqual(
            TextUtils.wrap_text(None, "Transcribing your question", self.font, 18),
            ["Transcribing your", "question"],
        )

    def test_breaks_only_an_overlong_word(self):
        self.assertEqual(
            TextUtils.wrap_text(None, "abcdefgh", self.font, 5),
            ["abcde", "fgh"],
        )

    def test_cjk_falls_back_to_character_wrap(self):
        self.assertEqual(
            TextUtils.wrap_text(None, "你好世界测试", self.font, 4),
            ["你好世界", "测试"],
        )

    def test_does_not_leave_boundary_whitespace(self):
        self.assertEqual(
            TextUtils.wrap_text(None, "one two three", self.font, 7),
            ["one two", "three"],
        )


if __name__ == "__main__":
    unittest.main()
