"""Synthetic password shapes only. No desktop, account or capture required."""
import importlib.util
import itertools
from pathlib import Path
import string
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("desk_see", ROOT / "desk-see.py")
see = importlib.util.module_from_spec(spec)
spec.loader.exec_module(see)


class RedactionTests(unittest.TestCase):
    def test_resident_numbers(self):
        for prefix in ("900101", "999999"):
            for sep in ("", "-", " - ", "–", " "):
                for digit in "0123456789":
                    head = prefix + sep + digit
                    for label in ("", "주민번호 ", "https://example.org/?id="):
                        text = label + head + "000000"
                        self.assertEqual(see.redact(text), label + head + "******")
                    rows = [([0, 0, len(head + "000000") * 10, 12], head + "000000")]
                    self.assertEqual(see.redact_rects(rows), [[len(head) * 10 - 5, -2, 70, 16]])
        for text in ("9" * 12, "9" * 14, "999999-90000000", "9999999-9000000"):
            self.assertEqual(see.redact(text), text)
        self.assertEqual(see.redact("token=9999999000000"), "token=999**********")

    def test_resident_image(self):
        from PIL import Image
        for sep in ("-", ""):
            text = "999999" + sep + "9000000"
            width = len(text) * 20
            image = Image.new("RGB", (width, 30), "white")
            rows = [([0, 0, width, 30], text)]
            see.paint_redactions(image, see.redact_rects(rows), 0, 0, width)
            # The usual half-character safety margin extends into the preceding digit.
            self.assertEqual([image.getpixel((x, 15))[0] for x in range(width)],
                             [255] * (width - 130) + [48] * 130)

    def test_split_resident_number(self):
        left = ([0, 0, 60, 16], "999999")
        dash = ([62, 0, 8, 16], "-")
        right = ([72, 0, 70, 16], "9000000")
        for rows in ([right, left], [right, dash, left], [right, (left[0], "999999-")]):
            self.assertEqual(see.redact_rows(rows)[0], "9******")
            self.assertEqual(see.redact_rects(rows), [[77, -2, 70, 20]])
        for x, y in ((72, 25), (200, 0)):
            self.assertFalse(see.redact_rects([left, ([x, y, 70, 16], right[1])]))

    def test_punctuation_pairs(self):
        for a, b in itertools.product(string.punctuation, repeat=2):
            for label in ("password=", "비밀번호: "):
                text = label + "Ab3d" + a + b + "Fg7h"
                self.assertEqual(see.redact(text), label + "Ab3****g7h")
                self.assertTrue(see.redact_rects([([0, 0, 200, 12], text)]))

    def test_unlabelled_ambiguous_values(self):
        self.assertEqual(see.redact("sfzh sure your data"), "sfzh **** **** data")
        for a, b in itertools.product(string.punctuation, repeat=2):
            self.assertEqual(see.redact("Ab3d" + a + b + "Fg7h"), "Ab******7h")
        for text in ("user2@example.org", "https://example.org/page?x=12", "report_2026.pdf"):
            self.assertEqual(see.redact(text), text)

    def test_long_keys_show_at_most_six_at_each_end(self):
        for size, ends in ((14, 2), (20, 5), (24, 6), (40, 6), (44, 6), (60, 6)):
            value = ("Ab3dE6gH9k" * 6)[:size]
            masked = value[:ends] + "*" * (size - 2 * ends) + value[-ends:]
            for label in ("", "EXAMPLE_LICENSE_KEY=", "EXAMPLE_LICENSE_KEY: ", "APP_V2_LONG_NAME_3=", "export EXAMPLE_ID="):
                text = label + value
                self.assertEqual(see.redact(text), label + masked)
                hidden = (len(label) + ends) * 10
                self.assertEqual(see.redact_rects([([0, 0, len(text) * 10, 16], text)]),
                                 [[hidden - 5, -2, (size - 2 * ends) * 10 + 10, 20]])
        self.assertEqual(see.redact("Ab3dE6gH9kAb3dE6gH9k=="), "Ab3dE**********6gH9k==")
        for text in ("app_env=production", "report IMG20261030", "https://example.org/?id=Ab3dE6gH9kAb3dE6gH9k"):
            self.assertEqual(see.redact(text), text)

    def test_password_lengths_and_quotes(self):
        for size, hidden in enumerate([0, 4, 1, 2, 3, 2, 3], 3):
            self.assertEqual(see.redact("pwd=" + "a" * size).count("*"), hidden)
        self.assertEqual(see.redact('password="Ab3d;&Fg7h"'), 'password="Ab3****g7h"')

    def test_separators(self):
        for sep in (" ", "  ", "\u00a0", "\u202f", "\u2009", "-", ""):
            for label in ("", "앱 비밀번호: ", "App password: "):
                value = sep.join("sfzh dosm yayb buhg".split())
                result = see.redact(label + value)
                self.assertEqual(len(result), len(label + value))
                if sep:
                    self.assertEqual(result, label + sep.join("sfzh **** **** buhg".split()))
                else:
                    self.assertNotIn("dosm", result)

    def test_context_is_local(self):
        text = "make sure your data"
        rows = [([0, 0, 150, 16], "App-specific password"), ([0, 35, 170, 16], text),
                ([0, 350, 170, 16], text), ([0, 50, 170, 16], "Save your work")]
        self.assertEqual(see.redact_rows(rows), [rows[0][1], "make **** **** data", text, rows[3][1]])

    def test_unordered_fragments_and_rectangles(self):
        rows = [([i * 50, 20 + i % 2, 40, 16], word)
                for i, word in enumerate("sfzh dosm yayb buhg".split())][::-1]
        self.assertEqual(see.redact_rows(rows), ["buhg", "****", "****", "sfzh"])
        self.assertEqual(len(see.redact_rects(rows)), 2)
        rows[0][0][0] += 200
        self.assertFalse(see.redact_rects(rows))
        rows[0][0][:2] = [150, 70]
        self.assertFalse(see.redact_rects(rows))

    def test_partial_rows_and_prose(self):
        rows = [([0, 0, 90, 15], "sfzh dosm"), ([100, 0, 90, 15], "yayb buhg")]
        self.assertEqual(see.redact_rows(rows), ["sfzh ****", "**** buhg"])
        for text in ("make sure your data", "make  sure your data", "iPhone15ProMax", "IMG20261030"):
            self.assertEqual(see.redact(text), text)

    def test_fusion_and_mac_read(self):
        words = "sfzh dosm yayb buhg".split()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.tsv"
            for role in ("", "AXStaticText\t"):
                path.write_text("".join(f"{50*i},0,40,16\t{role}{word}\n" for i, word in enumerate(words)))
                result = see.fuse(None if role else path, path if role else None, None)
                self.assertEqual([e["name"] for e in result], ["sfzh", "****", "****", "buhg"])
        lines = "".join(f"{50*i},20\t{word}\n" for i, word in enumerate(words))
        result = subprocess.run([sys.executable, "-B", str(ROOT / "desk-see.py"), "redact"],
                                input=lines, text=True, capture_output=True, check=True)
        self.assertEqual(result.stdout, lines.replace("dosm", "****").replace("yayb", "****"))

    def test_app_context_sample(self):
        import random
        rng = random.Random(1)
        for _ in range(10000):
            parts = ["".join(rng.choices(string.ascii_lowercase, k=4)) for _ in range(4)]
            self.assertEqual(see.redact(" ".join(parts)),
                             f"{parts[0]} **** **** {parts[3]}")

    def test_split_image(self):
        from PIL import Image
        image = Image.new("RGB", (220, 60), "white")
        rows = [([0, 0, 120, 16], "앱 비밀번호")]
        rows.extend(([i * 50, 24, 40, 16], word) for i, word in enumerate("sfzh sure your data".split()))
        see.paint_redactions(image, see.redact_rects(rows), 0, 0, 220)
        self.assertEqual([image.getpixel((x, 32))[0] for x in (20, 70, 120, 170)], [255, 48, 48, 255])

    def test_resource_addresses(self):
        asset = "bundle.a8Kd93Lx02Qz12345.js?v=1a2b3c4d5e6f7g8h#top"
        for prefix in ("https://cdn.example/", "http://localhost:8000/", "file:///tmp/", "/assets/",
                       "//cdn.example/", "./", "../", "static/css/", "", "C:\\assets\\"):
            text = "Load " + prefix + asset + " now"
            self.assertEqual(see.redact(text), text)
            self.assertFalse(see.redact_rects([([0, 0, 600, 12], text)]))
        for text in ('src="/assets/1234567890123456.png"', 'url(https://cdn.example/abcdef12345678901234)',
                     "a8Kd93Lx02Qz12345.css", "abcdef12345678901234.png", "/assets/0123456789012345"):
            self.assertEqual(see.redact(text), text)

    def test_resource_secrets(self):
        for key in ("token", "password", "Signature", "X-Amz-Signature", "access_token", "api_key", "to%6ben"):
            prefix = "../assets/app.js?v=1234567890123456&" + key + "="
            suffix = "&page=42#section"
            text = prefix + "abcdefghij" + suffix
            self.assertEqual(see.redact(text), prefix + "abc****hij" + suffix)
        self.assertEqual(see.redact("https://user:abcdefgh@host/path#token=abc"),
                         "https://user:ab****gh@host/path#token=***")
        self.assertNotEqual(see.redact("password=abcdef12345678901234.js"), "password=abcdef12345678901234.js")
        self.assertIn("****", see.redact("https://example.org/ghp_" + "a" * 24))
        text = "pwd=abcdefghij https://example.org/1234567890123456 pwd=abcdefghij"
        self.assertEqual(see.redact(text), text.replace("abcdefghij", "abc****hij"))

    def test_public_fields_between_secrets_stay_visible(self):
        text = "https://example.org/?password=abcdefghij&v=1234567890123456&token=abcdefghij"
        self.assertEqual(see.redact(text), text.replace("abcdefghij", "abc****hij"))
        rects = see.redact_rects([([0, 0, len(text) * 10, 16], text)])
        self.assertEqual(len(rects), 2)
        self.assertLess(rects[0][0] + rects[0][2], text.index("&v=") * 10)
        self.assertGreater(rects[1][0], text.index("&token") * 10)
