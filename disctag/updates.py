from __future__ import annotations

import hashlib
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import quote, unquote

import requests

from . import __version__, i18n
from .i18n import tr

REPOSITORY = "pretenderlu/DiscTag"
# CNB（cnb.cool）上的镜像仓库，由 .github/workflows/sync-cnb.yml 在 GitHub 发布后同步，国内访问更快。
# 网页接口不需要登录，返回的附件信息带 sha256。
MIRROR_HOST = "https://cnb.cool"
CNB_WEB_ACCEPT = "application/vnd.cnb.web+json"
# 未登录访问 GitHub API 按 IP 每小时限 60 次，超出后返回 403 或 429；
# 共用出口 IP（代理、公司网络）时很容易用完。
RATE_LIMITED_STATUSES = (403, 429)
INSTALLER = re.compile(r"DiscTagSetup-[^/\\]+\.exe")


class UpdateError(RuntimeError):
    pass


class _IncompleteDownload(Exception):
    """The stream ended before the expected size; usually a dropped connection, so worth retrying."""


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    url: str
    download_url: str = ""
    installer_name: str = ""
    size: int = 0
    sha256: str = ""
    alternate_url: str = ""
    notes: str = ""
    # 同一个安装包在另一处（GitHub 与 CNB 互为备用）的下载地址。
    mirror_url: str = ""


def version_key(value: str) -> tuple[int, ...]:
    parts = value.strip().lstrip("vV").split("-", 1)[0].split(".")
    numbers = []
    for part in parts:
        match = re.match(r"\d+", part)
        if not match:
            break
        numbers.append(int(match.group(0)))
    while len(numbers) < 4:
        numbers.append(0)
    return tuple(numbers)


def check_for_updates(current_version: str, repository: str = REPOSITORY, timeout: float = 10) -> UpdateInfo | None:
    """The newest published release if it is newer than ``current_version``, otherwise None.

    Asks GitHub first. When GitHub is unreachable or rate limited, asks the CNB mirror. When GitHub is rate
    limited and the mirror has nothing newer (it may still be syncing), reads the GitHub release page redirect.
    """
    try:
        return _check_github(current_version, repository, timeout)
    except (requests.RequestException, ValueError) as primary:
        try:
            info = _check_mirror(current_version, repository, timeout)
        except (requests.RequestException, ValueError):
            info, mirror_failed = None, True
        else:
            mirror_failed = False
        if info is not None:
            return info
        if _rate_limited(primary):
            return _check_release_page(current_version, repository, timeout)
        if mirror_failed:
            raise primary from None
        return None


def _rate_limited(error: Exception) -> bool:
    response = getattr(error, "response", None)
    return isinstance(error, requests.HTTPError) and response is not None and response.status_code in RATE_LIMITED_STATUSES


def _github_download_url(repository: str, tag: str, name: str) -> str:
    return f"https://github.com/{repository}/releases/download/{quote(tag, safe='')}/{quote(name, safe='')}"


def _mirror_download_url(repository: str, tag: str, name: str) -> str:
    return f"{MIRROR_HOST}/{repository}/-/releases/download/{quote(tag, safe='')}/{quote(name, safe='')}"


def _check_github(current_version: str, repository: str, timeout: float) -> UpdateInfo | None:
    response = requests.get(
        f"https://api.github.com/repos/{repository}/releases/latest",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"DiscTag/{current_version}",
        },
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("GitHub returned an unexpected release record")
    if payload.get("draft") or payload.get("prerelease"):
        return None
    tag = str(payload.get("tag_name", ""))
    url = str(payload.get("html_url", ""))
    if not tag or not url.startswith("https://github.com/"):
        return None
    if version_key(tag) <= version_key(current_version):
        return None
    assets = payload.get("assets") or []
    installer = next((asset for asset in assets if isinstance(asset, dict) and INSTALLER.fullmatch(str(asset.get("name", "")))), {})
    digest = str(installer.get("digest", "") or "")
    if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
        installer = {}
    name = str(installer.get("name", ""))
    return UpdateInfo(
        version=tag,
        url=url,
        download_url=installer.get("browser_download_url", ""),
        installer_name=name,
        size=int(installer.get("size", 0) or 0),
        sha256=digest.removeprefix("sha256:").lower() if installer else "",
        alternate_url=installer.get("url", ""),
        notes=str(payload.get("body", "") or ""),
        mirror_url=_mirror_download_url(repository, tag, name) if installer else "",
    )


def _check_mirror(current_version: str, repository: str, timeout: float) -> UpdateInfo | None:
    response = requests.get(
        f"{MIRROR_HOST}/{repository}/-/releases/latest",
        headers={"Accept": CNB_WEB_ACCEPT, "User-Agent": f"DiscTag/{current_version}"},
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("CNB returned an unexpected release record")
    if payload.get("is_draft") or payload.get("draft") or payload.get("is_prerelease") or payload.get("prerelease"):
        return None
    tag = str(payload.get("tag_ref", "") or payload.get("tag_name", "")).removeprefix("refs/tags/")
    if not tag or "/" in tag or version_key(tag) <= version_key(current_version):
        return None
    assets = payload.get("assets") or []
    installer = next((asset for asset in assets if isinstance(asset, dict) and INSTALLER.fullmatch(str(asset.get("name", "")))), {})
    digest = str(installer.get("hash_value", "") or "")
    path = str(installer.get("path", "") or "")
    if (
        str(installer.get("hash_algo", "") or "").lower() != "sha256"
        or not re.fullmatch(r"[0-9a-fA-F]{64}", digest)
        or not path.startswith(f"/{repository}/-/releases/download/")
        or ".." in path
    ):
        installer = {}
    name = str(installer.get("name", ""))
    return UpdateInfo(
        version=tag,
        url=f"{MIRROR_HOST}/{repository}/-/releases/tag/{quote(tag, safe='')}",
        download_url=MIRROR_HOST + path if installer else "",
        installer_name=name,
        size=int(installer.get("size_in_byte", 0) or installer.get("size", 0) or 0),
        sha256=digest.lower() if installer else "",
        notes=str(payload.get("body", "") or ""),
        mirror_url=_github_download_url(repository, tag, name) if installer else "",
    )


def _check_release_page(current_version: str, repository: str, timeout: float) -> UpdateInfo | None:
    """Reads the latest version from the release page redirect, which the API rate limit does not cover.

    The redirect carries no asset digests, so the result only links to the release page.
    """
    response = requests.head(
        f"https://github.com/{repository}/releases/latest",
        headers={"User-Agent": f"DiscTag/{current_version}"},
        timeout=timeout,
        allow_redirects=False,
    )
    response.raise_for_status()
    # 正常情况下跳转到 .../releases/tag/<tag>；仓库没有正式版时跳转到 .../releases，不算更新。
    location = str(response.headers.get("Location", ""))
    prefix = f"https://github.com/{repository}/releases/tag/"
    tag = unquote(location.removeprefix(prefix)) if location.startswith(prefix) else ""
    if not tag or "/" in tag or version_key(tag) <= version_key(current_version):
        return None
    return UpdateInfo(version=tag, url=location)


def _is_retryable(error: Exception) -> bool:
    if isinstance(error, requests.HTTPError):
        status = error.response.status_code if error.response is not None else 0
        return status == 429 or status >= 500
    return isinstance(error, (requests.ConnectionError, requests.Timeout, _IncompleteDownload))


def _fetch_stream(
    info: UpdateInfo,
    url: str,
    temporary: Path,
    progress: Callable[[int, int], None] | None,
) -> None:
    digest = hashlib.sha256()
    downloaded = 0
    with requests.get(
        url,
        headers={
            "Accept": "application/octet-stream",
            "User-Agent": f"DiscTag/{__version__}",
        },
        stream=True,
        timeout=(10, 60),
    ) as response:
        response.raise_for_status()
        total = info.size or int(response.headers.get("Content-Length", 0))
        with temporary.open("wb") as output:
            for chunk in response.iter_content(1024 * 1024):
                if not chunk:
                    continue
                output.write(chunk)
                digest.update(chunk)
                downloaded += len(chunk)
                if progress:
                    progress(downloaded, total)
    if info.size and downloaded != info.size:
        raise _IncompleteDownload(f"{downloaded}/{info.size}")
    if digest.hexdigest() != info.sha256.lower():
        raise UpdateError(tr("更新包校验失败，已阻止安装。"))


def _download_urls(info: UpdateInfo) -> list[str]:
    """Download addresses in the order to try; the Chinese interface starts with the CNB mirror."""
    if not info.mirror_url:
        return [info.download_url, info.download_url, *([info.alternate_url] if info.alternate_url else []), info.download_url]
    on_mirror = info.download_url.startswith(MIRROR_HOST + "/")
    mirror, github = (info.download_url, info.mirror_url) if on_mirror else (info.mirror_url, info.download_url)
    first, second = (mirror, github) if i18n.language() == "zh" else (github, mirror)
    return [first, second, *([info.alternate_url] if info.alternate_url else []), first]


def download_update(
    info: UpdateInfo,
    destination: Path,
    progress: Callable[[int, int], None] | None = None,
) -> Path:
    if not info.download_url:
        raise UpdateError(tr("该版本没有可自动安装的 Windows 安装包。"))
    if not info.sha256:
        raise UpdateError(tr("该版本缺少安装包校验信息，请前往发布页手动下载。"))
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".download")
    urls = _download_urls(info)
    last_error: Exception | None = None
    unavailable: set[str] = set()
    attempts = 0
    for url in urls:
        if url in unavailable:
            continue
        if attempts:
            time.sleep(2)
        attempts += 1
        try:
            _fetch_stream(info, url, temporary, progress)
            os.replace(temporary, destination)
            return destination
        except UpdateError:
            raise
        except Exception as exc:
            if not _is_retryable(exc):
                # 另一处可能还能下载（例如 CNB 尚未同步完、GitHub 在当前网络被拦截），换地址继续。
                if not info.mirror_url or not isinstance(exc, requests.HTTPError):
                    raise UpdateError(tr("下载失败：{0}", exc)) from exc
                unavailable.add(url)
            last_error = exc
        finally:
            temporary.unlink(missing_ok=True)
    if isinstance(last_error, _IncompleteDownload):
        raise UpdateError(tr("更新包下载不完整，请重试。")) from last_error
    raise UpdateError(tr("下载失败：{0}", last_error))
