import re
import shutil
import sys
from pathlib import Path


project = Path(SPECPATH)
version = re.search(r'__version__\s*=\s*"([^"]+)"', (project / "disctag" / "__init__.py").read_text(encoding="utf-8")).group(1)
executable = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
bundled_ffmpeg = project / "vendor" / executable
ffmpeg = str(bundled_ffmpeg) if bundled_ffmpeg.is_file() else shutil.which("ffmpeg")
if not ffmpeg:
    raise SystemExit("FFmpeg is required to build DiscTag.")

icon = project / "assets" / ("icon.icns" if sys.platform == "darwin" else "icon.ico")

a = Analysis(
    [str(project / "main.py")],
    pathex=[str(project)],
    binaries=[(ffmpeg, "vendor")],
    datas=[
        # 第二项是目标目录：文件会放到 assets/<文件名>。写成 assets/<文件名> 会多出一层同名目录。
        *(
            (str(asset), "assets")
            for asset in (project / "assets").iterdir()
            if sys.platform == "darwin" or asset.name not in {"icon.icns", "icon.svg"}
        ),
        (str(project / "LICENSE"), "."),
        (str(project / "THIRD_PARTY_NOTICES.md"), "."),
        (str(project / "licenses"), "licenses"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "numpy",
        "cryptography",
        "bcrypt",
        "setuptools",
        "pkg_resources",
        "wheel",
        "pip",
        "psutil",
        "yaml",
        "win32com",
        "pythonwin",
        "brotli",
        "brotlicffi",
        "zstandard",
        "PIL.AvifImagePlugin",
        "PIL._avif",
        "PIL.ImageCms",
        "PIL._imagingcms",
        "PIL.ImageQt",
        "unittest",
        "doctest",
        "pydoc",
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DiscTag",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="DiscTag",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="DiscTag.app",
        icon=str(icon),
        bundle_identifier="app.disctag.desktop",
        info_plist={
            "CFBundleDisplayName": "DiscTag",
            "CFBundleShortVersionString": version,
            "CFBundleVersion": version,
            "NSHighResolutionCapable": True,
        },
    )
