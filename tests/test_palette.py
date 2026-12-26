import re
import unittest
import unittest.mock
from dataclasses import fields
from pathlib import Path

from disctag import appearance
from disctag.ui import palette

ROOT = Path(__file__).resolve().parents[1]
HEX = re.compile(r"^#[0-9A-F]{6}$")
# 正文文字与其所在的背景，要求对比度 ≥ 4.5:1。
TEXT_PAIRS = [
    *(("ink", background) for background in (
        "background", "card", "field", "field_focus", "heading", "selection", "manual_row", "mismatch_row",
        "warning_row", "button", "button_hover", "button_pressed",
        "notice_info", "notice_success", "notice_warning", "notice_error",
    )),
    ("link", "background"), ("link", "card"),
    ("accent_text", "background"), ("accent_text", "card"), ("accent_text", "notice_info"),
    ("accent_text", "selection"), ("accent_text", "manual_row"),
    ("on_accent", "accent"), ("on_accent", "accent_hover"), ("on_accent", "accent_pressed"),
    ("button_text", "button"), ("button_text", "button_hover"),
    ("warning_text", "warning_row"), ("warning_text", "notice_warning"),
    ("success", "card"), ("success", "notice_success"), ("danger", "card"), ("danger", "notice_error"),
    ("tooltip_text", "tooltip"),
    ("header_text", "header"), ("header_muted", "header"), ("header_accent", "header"),
    ("header_text", "header_button"), ("header_text", "header_button_hover"),
]
MUTED_PAIRS = [("muted", "background"), ("muted", "card"), ("muted", "field")]
# 允许直接写颜色的地方：烟花彩蛋的配色，以及与彩蛋插画一致的纸张底色。
ALLOWED_LITERALS = {"fireworks.py": None, "easter_egg.py": {"#F5F0E7"}}


def luminance(color):
    channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    red, green, blue = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(foreground, background):
    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


class PaletteTests(unittest.TestCase):
    def tearDown(self):
        appearance.set_appearance("light")

    def test_every_role_is_a_hex_colour_in_both_palettes(self):
        for name, colors in (("light", palette.LIGHT), ("dark", palette.DARK)):
            for field in fields(palette.Palette):
                with self.subTest(appearance=name, role=field.name):
                    self.assertRegex(getattr(colors, field.name), HEX)

    def test_text_is_readable_on_its_background(self):
        for name, colors, muted_minimum in (("light", palette.LIGHT, 4.0), ("dark", palette.DARK, 4.5)):
            for pairs, minimum in ((TEXT_PAIRS, 4.5), (MUTED_PAIRS, muted_minimum)):
                for foreground, background in pairs:
                    with self.subTest(appearance=name, pair=f"{foreground} on {background}"):
                        ratio = contrast(getattr(colors, foreground), getattr(colors, background))
                        self.assertGreaterEqual(ratio, minimum)

    def test_current_follows_appearance(self):
        appearance.set_appearance("dark")
        self.assertIs(palette.current(), palette.DARK)
        appearance.set_appearance("light")
        self.assertIs(palette.current(), palette.LIGHT)

    def test_interface_colours_come_from_the_palette(self):
        literal = re.compile(r"""["'](#[0-9A-Fa-f]{3,8})["']""")
        for path in sorted((ROOT / "disctag").rglob("*.py")):
            if path.name == "palette.py" or path.name in ALLOWED_LITERALS and ALLOWED_LITERALS[path.name] is None:
                continue
            allowed = ALLOWED_LITERALS.get(path.name, set())
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for color in literal.findall(line):
                    with self.subTest(file=path.name, line=number):
                        self.assertIn(color.upper(), allowed, "colours belong in disctag/ui/palette.py")


class AppearanceTests(unittest.TestCase):
    def tearDown(self):
        appearance.set_appearance("light")

    def test_explicit_settings_win_over_the_system(self):
        with unittest.mock.patch.dict("os.environ", {"DISCTAG_APPEARANCE": "dark"}):
            self.assertEqual(appearance.resolve("light"), "light")
            self.assertEqual(appearance.resolve("dark"), "dark")

    def test_auto_follows_the_system(self):
        for system in ("light", "dark"):
            with unittest.mock.patch.dict("os.environ", {"DISCTAG_APPEARANCE": system}):
                self.assertEqual(appearance.resolve("auto"), system)
                self.assertEqual(appearance.resolve(None), system)
                self.assertEqual(appearance.resolve("unknown"), system)

    def test_unknown_appearance_falls_back_to_light(self):
        appearance.set_appearance("sepia")
        self.assertEqual(appearance.appearance(), "light")

    def test_macos_reads_the_global_interface_style(self):
        for output, expected in (("Dark\n", "dark"), ("", "light")):
            result = unittest.mock.Mock(stdout=output)
            with unittest.mock.patch.dict("os.environ", {"DISCTAG_APPEARANCE": ""}), \
                    unittest.mock.patch("disctag.appearance.sys.platform", "darwin"), \
                    unittest.mock.patch("disctag.appearance.subprocess.run", return_value=result) as run:
                self.assertEqual(appearance.system_appearance(), expected)
            self.assertEqual(run.call_args.args[0], ["defaults", "read", "-g", "AppleInterfaceStyle"])

    def test_system_lookup_failure_means_light(self):
        with unittest.mock.patch.dict("os.environ", {"DISCTAG_APPEARANCE": ""}), \
                unittest.mock.patch("disctag.appearance.sys.platform", "darwin"), \
                unittest.mock.patch("disctag.appearance.subprocess.run", side_effect=OSError):
            self.assertEqual(appearance.system_appearance(), "light")


if __name__ == "__main__":
    unittest.main()
