"""
In-app manual GitHub Releases update checker for PathNote.
Zero external dependencies (stdlib urllib + json), never sends telemetry or user data,
and only runs when explicitly triggered by the user.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
import urllib.error
import urllib.request

from PySide6.QtCore import QObject, QThread, Signal

from . import __github_repo__, __releases_url__, __version__


@dataclass(frozen=True)
class ReleaseInfo:
    tag_name: str
    version: str
    title: str
    body: str
    html_url: str
    setup_download_url: str
    published_at: str


def parse_version_tuple(version_str: str) -> tuple[int, ...]:
    """Parse semantic version string like 'v1.2.0' or '1.10.2-beta' into comparable integer tuple."""
    cleaned = version_str.strip().lstrip("vV")
    nums = [int(m) for m in re.findall(r"\d+", cleaned.split("-")[0])]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str = __version__) -> bool:
    """Return True if `latest` is strictly greater than `current`."""
    a = parse_version_tuple(latest)
    b = parse_version_tuple(current)
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    return a_pad > b_pad


def fetch_latest_release(repo: str = __github_repo__, timeout: float = 8.0) -> ReleaseInfo:
    """Query GitHub Releases API for the latest published release."""
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"PathNote/{__version__}",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))

    tag = str(data.get("tag_name") or "").strip()
    ver = tag.lstrip("vV")
    title = str(data.get("name") or tag or "PathNote 新版本").strip()
    body = str(data.get("body") or "").strip()
    html_url = str(data.get("html_url") or __releases_url__).strip()
    published_at = str(data.get("published_at") or "").strip()

    setup_url = ""
    for asset in data.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        aname = str(asset.get("name") or "")
        dl = str(asset.get("browser_download_url") or "")
        if aname.lower().endswith(".exe") and "setup" in aname.lower() and dl:
            setup_url = dl
            break

    return ReleaseInfo(
        tag_name=tag or f"v{__version__}",
        version=ver or __version__,
        title=title,
        body=body,
        html_url=html_url,
        setup_download_url=setup_url,
        published_at=published_at,
    )


class UpdateCheckWorker(QThread):
    """Background worker to fetch GitHub latest release without blocking the UI thread."""

    checkFinished = Signal(bool, object, str)  # (ok, ReleaseInfo | None, error_message)

    def __init__(self, repo: str = __github_repo__, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.repo = repo

    def run(self) -> None:
        try:
            info = fetch_latest_release(self.repo, timeout=8.0)
            self.checkFinished.emit(True, info, "")
        except urllib.error.HTTPError as exc:
            if exc.code == 403:
                self.checkFinished.emit(False, None, "GitHub API 访问频率受限，请稍后再试或直接打开 Releases 页面查看。")
            else:
                self.checkFinished.emit(False, None, f"检查更新失败（HTTP {exc.code}），请检查网络连接。")
        except Exception:
            self.checkFinished.emit(False, None, "无法连接到 GitHub（可能受网络环境影响），请稍后重试或手动前往 Releases 页面。")
