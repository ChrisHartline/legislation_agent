"""Congress.gov API v3 client."""

import re
from typing import Any

import requests

from legislation_agent.config import BILL_TYPE_MAP, CONGRESS_API_KEY, CONGRESS_BASE_URL


class CongressClient:
    def __init__(self) -> None:
        self._session = requests.Session()
        self._session.headers.update({"x-api-key": CONGRESS_API_KEY})

    def _get(self, path: str, params: dict | None = None) -> Any:
        params = params or {}
        params.setdefault("format", "json")
        resp = self._session.get(f"{CONGRESS_BASE_URL}{path}", params=params, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def parse_bill_id(self, identifier: str) -> tuple[str, int]:
        """Parse user-supplied bill identifier into (api_bill_type, bill_number).

        Handles: HR1234, H.R.1234, H.R. 1234, S.567, HJRES10, etc.
        Returns api_bill_type as lowercase string (e.g. 'hr', 's', 'hjres').
        """
        clean = re.sub(r"[\.\s]", "", identifier).upper()
        # Sort by length descending so HJRES is tried before HR
        for prefix in sorted(BILL_TYPE_MAP, key=len, reverse=True):
            if clean.startswith(prefix):
                number_part = clean[len(prefix):]
                if number_part.isdigit():
                    return BILL_TYPE_MAP[prefix], int(number_part)
        raise ValueError(
            f"Cannot parse bill identifier '{identifier}'. "
            "Expected format like HR1234, S.567, H.R. 1234, HJRES10."
        )

    def search_bills(
        self,
        query: str,
        congress: int = 119,
        limit: int = 10,
    ) -> list[dict]:
        data = self._get(
            "/bill",
            params={"query": query, "congress": congress, "limit": limit},
        )
        return data.get("bills", [])

    def get_bill(self, congress: int, bill_type: str, bill_number: int) -> dict:
        data = self._get(f"/bill/{congress}/{bill_type}/{bill_number}")
        return data.get("bill", {})

    def get_bill_text_versions(
        self, congress: int, bill_type: str, bill_number: int
    ) -> list[dict]:
        data = self._get(f"/bill/{congress}/{bill_type}/{bill_number}/text")
        return data.get("textVersions", [])

    def get_bill_actions(
        self, congress: int, bill_type: str, bill_number: int
    ) -> list[dict]:
        data = self._get(f"/bill/{congress}/{bill_type}/{bill_number}/actions")
        return data.get("actions", [])

    def get_best_xml_url(self, congress: int, bill_type: str, bill_number: int) -> str | None:
        """Return the URL for the most recent XML (USLM) version of a bill, or None."""
        versions = self.get_bill_text_versions(congress, bill_type, bill_number)
        for version in versions:
            for fmt in version.get("formats", []):
                if fmt.get("type", "").upper() == "XML":
                    return fmt.get("url")
        return None

    def get_best_pdf_url(self, congress: int, bill_type: str, bill_number: int) -> str | None:
        """Return the URL for the most recent PDF version of a bill, or None."""
        versions = self.get_bill_text_versions(congress, bill_type, bill_number)
        for version in versions:
            for fmt in version.get("formats", []):
                if fmt.get("type", "").upper() == "PDF":
                    return fmt.get("url")
        return None
