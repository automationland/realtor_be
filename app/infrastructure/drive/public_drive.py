"""Read Drive folders and files shared as "anyone with the link", without a Google login.

The folder listing is Drive's public embed page, so it only sees the folder's own files (not subfolders).
"""

import re
import time

import httpx

_LIST = 'https://drive.google.com/embeddedfolderview?id={}'
_THUMB = 'https://drive.google.com/thumbnail?id={}&sz=w{}'
_ENTRY_RE = re.compile(r'class="flip-entry" id="entry-([\w-]+)".*?<a href="([^"]*)".*?flip-entry-title">([^<]*)<', re.S)
_RETRY_STATUS = {429, 500, 502, 503, 504}


class DriveUnavailable(Exception):
    """The folder or file is gone, private, or not an image."""


class PublicDrive:
    def __init__(self, client: httpx.Client | None = None, retries: int = 3, pause_s: float = 2.0):
        self._http = client or httpx.Client(
            timeout=30, follow_redirects=True, headers={'User-Agent': 'Mozilla/5.0 (realtor-ai media sync)'}
        )
        self._retries = retries
        self._pause_s = pause_s

    def _get(self, url: str) -> httpx.Response:
        for attempt in range(self._retries + 1):
            try:
                r = self._http.get(url)
            except httpx.TransportError:
                if attempt == self._retries:
                    raise
            else:
                if r.status_code not in _RETRY_STATUS or attempt == self._retries:
                    return r
            time.sleep(self._pause_s * 2**attempt)
        raise AssertionError('unreachable')

    def list_files(self, folder_id: str) -> list[tuple[str, str]]:
        """(file id, file name) of the folder's own files, in Drive's order."""
        r = self._get(_LIST.format(folder_id))
        if r.status_code != 200:
            raise DriveUnavailable(f'folder {r.status_code}')
        return [(fid, name.strip()) for fid, href, name in _ENTRY_RE.findall(r.text) if '/file/d/' in href]

    def image(self, file_id: str, width: int = 1600) -> bytes:
        """The file rendered as an image at most ``width`` pixels wide (Drive's own thumbnail)."""
        r = self._get(_THUMB.format(file_id, width))
        if r.status_code != 200 or not r.headers.get('content-type', '').startswith('image/'):
            raise DriveUnavailable(f'image {r.status_code}')
        return r.content
