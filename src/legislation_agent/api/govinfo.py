"""GovInfo.gov API client and general URL downloader."""

import requests

from legislation_agent.config import GOVINFO_API_KEY, GOVINFO_BASE_URL


class GovInfoClient:
    def __init__(self) -> None:
        self._session = requests.Session()

    def download_url(self, url: str) -> bytes:
        """Download content from any URL (Congress.gov or GovInfo.gov)."""
        params = {}
        if "govinfo.gov" in url:
            params["api_key"] = GOVINFO_API_KEY
        resp = self._session.get(url, params=params, timeout=60)
        resp.raise_for_status()
        return resp.content

    def get_package_summary(self, package_id: str) -> dict:
        resp = self._session.get(
            f"{GOVINFO_BASE_URL}/packages/{package_id}/summary",
            params={"api_key": GOVINFO_API_KEY},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()

    def download_package(self, package_id: str, content_type: str = "xml") -> bytes:
        resp = self._session.get(
            f"{GOVINFO_BASE_URL}/packages/{package_id}/{content_type}",
            params={"api_key": GOVINFO_API_KEY},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.content
