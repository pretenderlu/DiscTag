import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from disctag.updates import UpdateError, UpdateInfo, check_for_updates, download_update, version_key

DIGEST = "a" * 64


def release(tag, digest=DIGEST, size=10, prerelease=False, body="- 修复若干问题"):
    asset = {"name": "DiscTagSetup-x.exe", "browser_download_url": "https://example.invalid/setup.exe", "size": size}
    if digest is not None:
        asset["digest"] = "sha256:" + digest
    return {"tag_name": tag, "html_url": "https://github.com/pretenderlu/DiscTag/releases/" + tag,
            "assets": [asset], "prerelease": prerelease, "draft": False, "body": body}


def payload_response(payload):
    response = Mock()
    response.json.return_value = payload
    return response


class UpdateTests(unittest.TestCase):
    def test_version_key(self):
        self.assertGreater(version_key("v1.6.10"), version_key("1.6.9"))
        self.assertEqual(version_key("1.7"), (1, 7, 0, 0))

    def test_newer_release_with_digest_offers_download(self):
        with patch("disctag.updates.requests.get", return_value=payload_response(release("v9.9.9"))):
            info = check_for_updates("1.6.5")
        self.assertEqual(info.download_url, "https://example.invalid/setup.exe")
        self.assertEqual(info.sha256, DIGEST)
        self.assertEqual(info.notes, "- 修复若干问题")

    def test_release_notes_come_from_body(self):
        with patch("disctag.updates.requests.get",
                   return_value=payload_response(release("v9.9.9", body="- 新增 A\n- 修复 B"))):
            info = check_for_updates("1.6.5")
        self.assertEqual(info.notes, "- 新增 A\n- 修复 B")

    def test_release_without_body_has_empty_notes(self):
        payload = release("v9.9.9")
        del payload["body"]
        with patch("disctag.updates.requests.get", return_value=payload_response(payload)):
            info = check_for_updates("1.6.5")
        self.assertEqual(info.notes, "")

    def test_release_without_digest_disables_download(self):
        with patch("disctag.updates.requests.get", return_value=payload_response(release("v9.9.9", digest=None))):
            info = check_for_updates("1.6.5")
        self.assertEqual(info.download_url, "")
        self.assertEqual(info.sha256, "")

    def test_older_or_same_release_is_ignored(self):
        for tag in ("v1.6.5", "v1.6.4"):
            with self.subTest(tag=tag), \
                    patch("disctag.updates.requests.get", return_value=payload_response(release(tag))):
                self.assertIsNone(check_for_updates("1.6.5"))

    def test_prerelease_is_ignored(self):
        with patch("disctag.updates.requests.get",
                   return_value=payload_response(release("v9.9.9", prerelease=True))):
            self.assertIsNone(check_for_updates("1.6.5"))

    @staticmethod
    def rate_limited(status=403):
        response = Mock(status_code=status)
        response.raise_for_status.side_effect = requests.HTTPError(f"{status}", response=response)
        return response

    @staticmethod
    def redirect(location):
        return Mock(status_code=302, headers={"Location": location})

    def test_rate_limited_api_falls_back_to_release_page(self):
        page = "https://github.com/pretenderlu/DiscTag/releases/tag/v9.9.9"
        for status in (403, 429):
            with self.subTest(status=status), \
                    patch("disctag.updates.requests.get", return_value=self.rate_limited(status)), \
                    patch("disctag.updates.requests.head", return_value=self.redirect(page)) as head:
                info = check_for_updates("1.6.5")
            self.assertEqual(head.call_args.args[0], "https://github.com/pretenderlu/DiscTag/releases/latest")
            self.assertFalse(head.call_args.kwargs["allow_redirects"])
            self.assertEqual((info.version, info.url), ("v9.9.9", page))
            # 跳转地址里没有 sha256，只能打开发布页，不能在应用内直接安装。
            self.assertEqual((info.download_url, info.sha256), ("", ""))

    def test_release_page_fallback_ignores_old_or_unexpected_redirects(self):
        for location in (
            "https://github.com/pretenderlu/DiscTag/releases/tag/v1.6.5",
            "https://github.com/pretenderlu/DiscTag/releases",
            "https://github.com/someone/else/releases/tag/v9.9.9",
            "https://github.com/pretenderlu/DiscTag/releases/tag/v9.9.9/extra",
            "",
        ):
            with self.subTest(location=location), \
                    patch("disctag.updates.requests.get", return_value=self.rate_limited()), \
                    patch("disctag.updates.requests.head", return_value=self.redirect(location)):
                self.assertIsNone(check_for_updates("1.6.5"))

    def test_other_api_errors_do_not_use_release_page(self):
        with patch("disctag.updates.requests.get", return_value=self.rate_limited(500)), \
                patch("disctag.updates.requests.head") as head:
            with self.assertRaises(requests.HTTPError):
                check_for_updates("1.6.5")
        head.assert_not_called()

    @staticmethod
    def mirror_release(tag="v9.9.9", name="DiscTagSetup-v9.9.9.exe", path=None, algo="sha256"):
        return {
            "tag_ref": "refs/tags/" + tag,
            "is_draft": False,
            "is_prerelease": False,
            "body": "镜像说明",
            "assets": [{
                "name": name,
                "size_in_byte": 123,
                "hash_algo": algo,
                "hash_value": DIGEST,
                "path": path or f"/pretenderlu/DiscTag/-/releases/download/{tag}/{name}",
            }],
        }

    @staticmethod
    def routed(github, mirror):
        """A requests.get stand-in that answers GitHub API and CNB requests separately."""
        def get(url, **kwargs):
            reply = github if url.startswith("https://api.github.com/") else mirror
            if isinstance(reply, Exception):
                raise reply
            if isinstance(reply, dict):
                return payload_response(reply)
            return reply
        return get

    def test_github_result_offers_the_cnb_mirror(self):
        with patch("disctag.updates.requests.get", return_value=payload_response(release("v9.9.9"))):
            info = check_for_updates("1.6.5")
        self.assertEqual(info.mirror_url, "https://cnb.cool/pretenderlu/DiscTag/-/releases/download/v9.9.9/DiscTagSetup-x.exe")

    def test_unreachable_github_falls_back_to_cnb_mirror(self):
        get = self.routed(requests.ConnectionError("blocked"), self.mirror_release())
        with patch("disctag.updates.requests.get", side_effect=get) as mock_get, \
                patch("disctag.updates.requests.head") as head:
            info = check_for_updates("1.6.5")
        mirror_call = mock_get.call_args_list[1]
        self.assertEqual(mirror_call.args[0], "https://cnb.cool/pretenderlu/DiscTag/-/releases/latest")
        self.assertEqual(mirror_call.kwargs["headers"]["Accept"], "application/vnd.cnb.web+json")
        head.assert_not_called()
        self.assertEqual(info.version, "v9.9.9")
        self.assertEqual(info.url, "https://cnb.cool/pretenderlu/DiscTag/-/releases/tag/v9.9.9")
        self.assertEqual(info.download_url, "https://cnb.cool/pretenderlu/DiscTag/-/releases/download/v9.9.9/DiscTagSetup-v9.9.9.exe")
        self.assertEqual(info.mirror_url, "https://github.com/pretenderlu/DiscTag/releases/download/v9.9.9/DiscTagSetup-v9.9.9.exe")
        self.assertEqual((info.size, info.sha256, info.notes), (123, DIGEST, "镜像说明"))

    def test_cnb_mirror_without_trusted_installer_only_links_the_page(self):
        for release_record in (
            self.mirror_release(algo="md5"),
            self.mirror_release(path="/someone/else/-/releases/download/v9.9.9/DiscTagSetup-v9.9.9.exe"),
            self.mirror_release(path="/pretenderlu/DiscTag/-/releases/download/../../x/DiscTagSetup-v9.9.9.exe"),
            self.mirror_release(name="Other.exe"),
        ):
            with self.subTest(asset=release_record["assets"][0]), \
                    patch("disctag.updates.requests.get", side_effect=self.routed(requests.Timeout(), release_record)):
                info = check_for_updates("1.6.5")
            self.assertEqual(info.version, "v9.9.9")
            self.assertEqual((info.download_url, info.sha256, info.mirror_url), ("", "", ""))

    def test_cnb_mirror_with_nothing_newer(self):
        # GitHub 连不上、镜像也没有新版本时，不提示更新。
        for record in (self.mirror_release(tag="v1.6.5"), {**self.mirror_release(), "is_prerelease": True}):
            with self.subTest(record=record["tag_ref"]), \
                    patch("disctag.updates.requests.get", side_effect=self.routed(requests.ConnectionError(), record)):
                self.assertIsNone(check_for_updates("1.6.5"))

    def test_rate_limited_github_prefers_mirror_then_release_page(self):
        page = "https://github.com/pretenderlu/DiscTag/releases/tag/v9.9.9"
        with patch("disctag.updates.requests.get", side_effect=self.routed(self.rate_limited(), self.mirror_release())), \
                patch("disctag.updates.requests.head") as head:
            info = check_for_updates("1.6.5")
        head.assert_not_called()
        self.assertEqual(info.sha256, DIGEST)
        # 镜像尚未同步到新版本时，改用 GitHub 发布页的跳转地址。
        with patch("disctag.updates.requests.get", side_effect=self.routed(self.rate_limited(), self.mirror_release(tag="v1.6.5"))), \
                patch("disctag.updates.requests.head", return_value=self.redirect(page)):
            info = check_for_updates("1.6.5")
        self.assertEqual((info.version, info.url, info.download_url), ("v9.9.9", page, ""))

    def test_unreachable_github_and_mirror_raise_the_github_error(self):
        error = requests.ConnectionError("github down")
        with patch("disctag.updates.requests.get", side_effect=self.routed(error, requests.ConnectionError("cnb down"))):
            with self.assertRaises(requests.ConnectionError) as context:
                check_for_updates("1.6.5")
        self.assertIs(context.exception, error)

    def mirrored_info(self, content):
        return UpdateInfo("v9.9.9", "https://x", download_url="https://github.com/dl",
                          mirror_url="https://cnb.cool/pretenderlu/DiscTag/-/releases/download/v9.9.9/setup.exe",
                          sha256=hashlib.sha256(content).hexdigest())

    def test_download_order_follows_interface_language(self):
        content = b"installer-bytes"
        info = self.mirrored_info(content)
        for language, first in (("zh", info.mirror_url), ("en", info.download_url)):
            with self.subTest(language=language), tempfile.TemporaryDirectory() as directory, \
                    patch("disctag.updates.i18n.language", return_value=language):
                get = Mock(return_value=self.stream([content]))
                self.download(info, get, directory)
            self.assertEqual(get.call_args.args[0], first)

    def test_download_skips_a_missing_mirror_and_uses_github(self):
        # 刚发布时 CNB 可能还没同步完，镜像返回 404 时直接换 GitHub。
        content = b"installer-bytes"
        info = self.mirrored_info(content)
        get = Mock(side_effect=[self.failing_response(404), self.stream([content])])
        with tempfile.TemporaryDirectory() as directory, \
                patch("disctag.updates.i18n.language", return_value="zh"), \
                patch("disctag.updates.time.sleep"):
            result = self.download(info, get, directory)
            self.assertEqual(result.read_bytes(), content)
        self.assertEqual([call.args[0] for call in get.call_args_list], [info.mirror_url, info.download_url])

    def test_download_fails_when_both_hosts_refuse(self):
        info = self.mirrored_info(b"x")
        get = Mock(return_value=self.failing_response(404))
        with tempfile.TemporaryDirectory() as directory, patch("disctag.updates.time.sleep"):
            with self.assertRaises(UpdateError):
                self.download(info, get, directory)
        self.assertEqual(get.call_count, 2)

    def download(self, info, get_mock, directory):
        destination = Path(directory) / "setup.exe"
        with patch("disctag.updates.requests.get", get_mock):
            return download_update(info, destination)

    def stream(self, chunks):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.iter_content.return_value = iter(chunks)
        response.headers = {}
        return response

    def failing_response(self, status):
        response = self.stream([])
        response.raise_for_status.side_effect = requests.HTTPError(
            f"{status} Server Error", response=Mock(status_code=status)
        )
        return response

    def test_download_verifies_sha256(self):
        content = b"installer-bytes"
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl", sha256=hashlib.sha256(content).hexdigest())
        with tempfile.TemporaryDirectory() as directory:
            result = self.download(info, Mock(return_value=self.stream([content[:5], content[5:]])), directory)
            self.assertEqual(result.read_bytes(), content)

    def test_download_rejects_bad_sha256(self):
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl", sha256="0" * 64)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(UpdateError):
                self.download(info, Mock(return_value=self.stream([b"data"])), directory)
            self.assertFalse((Path(directory) / "setup.exe").exists())
            self.assertFalse((Path(directory) / "setup.download").exists())

    def test_download_rejects_size_mismatch(self):
        content = b"short"
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl",
                          size=100, sha256=hashlib.sha256(content).hexdigest())
        get = Mock(side_effect=lambda *args, **kwargs: self.stream([content]))
        with tempfile.TemporaryDirectory() as directory, \
                patch("disctag.updates.time.sleep"):
            with self.assertRaises(UpdateError) as context:
                self.download(info, get, directory)
            self.assertFalse((Path(directory) / "setup.exe").exists())
            self.assertFalse((Path(directory) / "setup.download").exists())
        self.assertIn("不完整", str(context.exception))
        self.assertEqual(get.call_count, 3)

    def test_download_requires_sha256(self):
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl", sha256="")
        with tempfile.TemporaryDirectory() as directory:
            get = Mock()
            with self.assertRaises(UpdateError):
                self.download(info, get, directory)
            get.assert_not_called()

    def test_download_retries_retryable_status(self):
        content = b"installer-bytes"
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl",
                          sha256=hashlib.sha256(content).hexdigest())
        get = Mock(side_effect=[self.failing_response(504), self.stream([content])])
        with tempfile.TemporaryDirectory() as directory, \
                patch("disctag.updates.time.sleep") as sleep:
            result = self.download(info, get, directory)
            self.assertEqual(result.read_bytes(), content)
        self.assertEqual(get.call_count, 2)
        sleep.assert_called_once_with(2)

    def test_download_falls_back_to_alternate_url(self):
        content = b"installer-bytes"
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl",
                          alternate_url="https://api.github.com/assets/1",
                          sha256=hashlib.sha256(content).hexdigest())
        get = Mock(side_effect=[self.failing_response(504), self.failing_response(504),
                                self.stream([content])])
        with tempfile.TemporaryDirectory() as directory, \
                patch("disctag.updates.time.sleep"):
            result = self.download(info, get, directory)
            self.assertEqual(result.read_bytes(), content)
        self.assertEqual(get.call_count, 3)
        self.assertEqual(get.call_args_list[2].args[0], "https://api.github.com/assets/1")

    def test_download_without_alternate_only_uses_download_url(self):
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl", sha256=DIGEST)
        get = Mock(return_value=self.failing_response(504))
        with tempfile.TemporaryDirectory() as directory, \
                patch("disctag.updates.time.sleep"):
            with self.assertRaises(UpdateError):
                self.download(info, get, directory)
        self.assertEqual(get.call_count, 3)
        for call in get.call_args_list:
            self.assertEqual(call.args[0], "https://dl")

    def test_download_does_not_retry_client_errors(self):
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl", sha256=DIGEST)
        get = Mock(return_value=self.failing_response(404))
        with tempfile.TemporaryDirectory() as directory, \
                patch("disctag.updates.time.sleep") as sleep:
            with self.assertRaises(UpdateError):
                self.download(info, get, directory)
            self.assertFalse((Path(directory) / "setup.download").exists())
        get.assert_called_once()
        sleep.assert_not_called()

    def test_download_retries_truncated_stream_and_falls_back(self):
        content = b"installer-bytes"
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl",
                          alternate_url="https://api.github.com/assets/1",
                          size=len(content), sha256=hashlib.sha256(content).hexdigest())
        get = Mock(side_effect=[self.stream([content[:4]]), self.stream([content[:8]]), self.stream([content])])
        with tempfile.TemporaryDirectory() as directory, \
                patch("disctag.updates.time.sleep") as sleep:
            result = self.download(info, get, directory)
            self.assertEqual(result.read_bytes(), content)
        self.assertEqual(get.call_count, 3)
        self.assertEqual(get.call_args_list[2].args[0], "https://api.github.com/assets/1")
        self.assertEqual(sleep.call_count, 2)

    def test_download_does_not_retry_checksum_mismatch(self):
        content = b"installer-bytes"
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl",
                          alternate_url="https://api.github.com/assets/1",
                          size=len(content), sha256=hashlib.sha256(b"something else").hexdigest())
        get = Mock(return_value=self.stream([content]))
        with tempfile.TemporaryDirectory() as directory, \
                patch("disctag.updates.time.sleep") as sleep:
            with self.assertRaises(UpdateError) as context:
                self.download(info, get, directory)
            self.assertFalse((Path(directory) / "setup.download").exists())
        self.assertIn("校验失败", str(context.exception))
        get.assert_called_once()
        sleep.assert_not_called()

    def test_download_fails_after_all_attempts(self):
        info = UpdateInfo("v9.9.9", "https://x", download_url="https://dl",
                          alternate_url="https://api.github.com/assets/1", sha256=DIGEST)
        get = Mock(return_value=self.failing_response(504))
        with tempfile.TemporaryDirectory() as directory, \
                patch("disctag.updates.time.sleep") as sleep:
            with self.assertRaises(UpdateError) as context:
                self.download(info, get, directory)
            self.assertFalse((Path(directory) / "setup.download").exists())
            self.assertFalse((Path(directory) / "setup.exe").exists())
        self.assertIn("下载失败", str(context.exception))
        self.assertEqual(get.call_count, 4)
        self.assertEqual(sleep.call_count, 3)
