import re
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from unittest.mock import patch

from disctag import __version__

PROJECT = Path(__file__).resolve().parent.parent


class ReleaseConsistencyTests(unittest.TestCase):
    def test_readme_mentions_current_version(self):
        readme = (PROJECT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"当前版本：**v{__version__}**", readme)
        self.assertIn(f"DiscTagSetup-v{__version__}.exe", readme)
        self.assertEqual(set(re.findall(r"DiscTagSetup-v([\d.]+)\.exe", readme)), {__version__})

    def test_license_notices_are_present(self):
        self.assertTrue((PROJECT / "LICENSE").is_file())
        self.assertTrue((PROJECT / "THIRD_PARTY_NOTICES.md").is_file())
        for name in ("LGPL-2.1.txt", "GPL-2.0.txt", "TkDND.txt", "tkinterdnd2-MIT.txt"):
            self.assertTrue((PROJECT / "licenses" / name).is_file(), name)

    def test_notices_match_pinned_ffmpeg(self):
        script = (PROJECT / "scripts" / "build_ffmpeg.sh").read_text(encoding="utf-8")
        version = re.search(r"^FFMPEG_VERSION=(\S+)", script, re.M).group(1)
        notices = (PROJECT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        self.assertIn(f"FFmpeg {version}", notices)
        self.assertIn(f"ffmpeg-{version}.tar.xz", notices)


class ResourcePathTests(unittest.TestCase):
    def test_assets_resolve_from_source_checkout(self):
        from disctag.ui.common import _resource_path

        self.assertTrue(_resource_path("assets/icon.png").is_file())

    def spec_datas(self, platform):
        """Runs DiscTag.spec with stand-ins for the PyInstaller classes and returns its data entries."""
        captured = {}

        def analysis(*_args, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(pure=[], scripts=[], binaries=[], datas=kwargs["datas"])

        namespace = {
            "SPECPATH": str(PROJECT),
            "Analysis": analysis,
            **{name: lambda *_args, **_kwargs: None for name in ("PYZ", "EXE", "COLLECT", "BUNDLE")},
        }
        with patch("shutil.which", return_value="ffmpeg"), patch("sys.platform", platform):
            exec(compile((PROJECT / "DiscTag.spec").read_text(encoding="utf-8"), "DiscTag.spec", "exec"), namespace)
        return captured["datas"]

    def test_spec_bundles_files_where_the_app_reads_them(self):
        """The second item of a PyInstaller data entry is a directory, so files must land at the paths read at run time."""
        sys.path.insert(0, str(PROJECT))
        try:
            from build_app import REQUIRED_FILES
        finally:
            sys.path.remove(str(PROJECT))
        for platform in ("win32", "darwin"):
            bundled = set()
            for source, destination in self.spec_datas(platform):
                source = Path(source)
                files = [source] if source.is_file() else [path for path in source.rglob("*") if path.is_file()]
                for path in files:
                    relative = path.name if source.is_file() else path.relative_to(source).as_posix()
                    bundled.add(PurePosixPath(destination, relative).as_posix().removeprefix("./"))
            with self.subTest(platform=platform):
                self.assertLessEqual(set(REQUIRED_FILES), bundled)
                self.assertIn("assets/easter-egg-preview.png", bundled)

    def test_installer_replaces_the_runtime_folder(self):
        """Upgrades must not keep files from the previous version: v2.0.1–v2.5.1 installed each image as a folder of
        the same name, which made the next installer fail to write the image and stop."""
        script = (PROJECT / "installer" / "DiscTag.iss").read_text(encoding="utf-8")
        section = re.search(r"^\[InstallDelete\]\n(.*?)(?=^\[)", script, re.M | re.S)
        self.assertIsNotNone(section)
        self.assertIn('Type: filesandordirs; Name: "{app}\\_internal"', section.group(1))

    def test_build_check_reports_missing_files(self):
        sys.path.insert(0, str(PROJECT))
        try:
            from build_app import REQUIRED_FILES, missing_files
        finally:
            sys.path.remove(str(PROJECT))
        with tempfile.TemporaryDirectory() as folder:
            bundle = Path(folder)
            # 旧的打包方式：文件被放进与文件同名的目录。
            (bundle / "assets" / "icon.png").mkdir(parents=True)
            (bundle / "assets" / "icon.png" / "icon.png").write_bytes(b"")
            self.assertEqual(missing_files(bundle), list(REQUIRED_FILES))
            for name in REQUIRED_FILES:
                path = bundle / name
                if path.is_dir():
                    (path / path.name).unlink()
                    path.rmdir()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"")
            self.assertEqual(missing_files(bundle), [])


if __name__ == "__main__":
    unittest.main()
