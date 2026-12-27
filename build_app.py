import subprocess
import sys
from pathlib import Path

# 应用运行时读取的文件（相对于打包目录）。缺少任何一个时构建失败，而不是让图标、彩蛋或许可声明悄悄消失。
REQUIRED_FILES = (
    "assets/icon.png",
    "assets/easter-egg-preview.png",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "licenses/LGPL-2.1.txt",
)


def missing_files(bundle: Path) -> list[str]:
    return [name for name in REQUIRED_FILES if not (bundle / name).is_file()]


if __name__ == "__main__":
    project = Path(__file__).resolve().parent
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(project / "DiscTag.spec")],
        cwd=project,
        check=True,
    )
    # macOS 也会生成 dist/DiscTag 目录，DiscTag.app 由它打包而成。
    missing = missing_files(project / "dist" / "DiscTag" / "_internal")
    if missing:
        raise SystemExit(f"Missing from the build: {', '.join(missing)}")
    if sys.platform == "darwin":
        print(f"Application: {project / 'dist' / 'DiscTag.app'}")
    else:
        print(f"Application: {project / 'dist' / 'DiscTag' / 'DiscTag.exe'}")
