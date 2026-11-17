"""Bounded client for Arbeitnow's public, paginated job-board API."""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any

API_URL = "https://www.arbeitnow.com/api/job-board-api"
SOURCE = "Arbeitnow"
MAX_PAGES = 5
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_DESCRIPTION_CHARS = 20_000


class ArbeitnowSourceError(Exception):
    """Safe source failure with a bounded machine-readable reason."""

    reason = "source_error"

    def __init__(self, reason: str | None = None):
        self.reason = (reason or type(self).reason)[:80]
        super().__init__(self.reason)


class ArbeitnowRateLimitError(ArbeitnowSourceError):
    reason = "source_rate_limited"


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def _text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    parser = _TextParser()
    parser.feed(html.unescape(value))
    parser.close()
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()[:MAX_DESCRIPTION_CHARS]


def _string(value: Any) -> str | None:
    return value.strip() or None if isinstance(value, str) else None


def _timestamp(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return datetime.fromtimestamp(value, timezone.utc).isoformat().replace("+00:00", "Z")
    except (OverflowError, OSError, ValueError):
        return None


def _default_transport(url: str, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        if error.code == 429:
            raise ArbeitnowRateLimitError() from None
        raise ArbeitnowSourceError("source_http_error") from None
    except (TimeoutError, urllib.error.URLError, OSError):
        raise ArbeitnowSourceError("source_unavailable") from None
    if len(body) > MAX_RESPONSE_BYTES:
        raise ArbeitnowSourceError("source_response_too_large")
    return body


class ArbeitnowClient:
    """Fetch at most five pages; keywords and location are filtered locally."""

    def __init__(
        self,
        *,
        transport: Callable[[str, float], bytes] | None = None,
        max_pages: int = MAX_PAGES,
        timeout_seconds: float = 10,
    ):
        if isinstance(max_pages, bool) or not isinstance(max_pages, int) or max_pages < 1:
            raise ValueError("max_pages must be a positive integer")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.transport = transport or _default_transport
        self.max_pages = max_pages
        self.timeout_seconds = timeout_seconds

    def search(self, query: Mapping[str, Any]) -> list[dict[str, Any]]:
        keywords = query.get("keywords")
        if not isinstance(keywords, list):
            raise ValueError("query keywords must be a list")
        terms = [term.strip().casefold() for term in keywords if isinstance(term, str) and term.strip()]
        if not terms:
            raise ValueError("query requires at least one keyword")
        region = query.get("region")
        if region is not None and not isinstance(region, str):
            raise ValueError("query region must be a string")
        region = region.strip().casefold() if isinstance(region, str) else ""

        found: list[dict[str, Any]] = []
        fetched_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        page = 1
        for _ in range(self.max_pages):
            url = f"{API_URL}?{urllib.parse.urlencode({'page': page})}"
            try:
                payload = json.loads(self.transport(url, self.timeout_seconds))
            except ArbeitnowSourceError:
                raise
            except urllib.error.HTTPError as error:
                if error.code == 429:
                    raise ArbeitnowRateLimitError() from None
                raise ArbeitnowSourceError("source_http_error") from None
            except (TimeoutError, urllib.error.URLError, OSError):
                raise ArbeitnowSourceError("source_unavailable") from None
            except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
                raise ArbeitnowSourceError("source_invalid_response") from None
            except Exception:
                raise ArbeitnowSourceError("source_unavailable") from None
            if not isinstance(payload, Mapping) or not isinstance(payload.get("data"), list):
                raise ArbeitnowSourceError("source_invalid_response")

            for item in payload["data"]:
                if not isinstance(item, Mapping):
                    continue
                title = _string(item.get("title"))
                slug = _string(item.get("slug"))
                url = _string(item.get("url"))
                location = _string(item.get("location")) or ""
                description = _text(item.get("description"))
                if not title or not slug or not url:
                    continue
                normalized_location = location.casefold()
                if not any(country in normalized_location for country in ("netherlands", "germany")):
                    continue
                if region and region not in normalized_location:
                    continue
                tags = item.get("tags") if isinstance(item.get("tags"), list) else []
                searchable = " ".join(
                    [title, _string(item.get("company_name")) or "", location, description]
                    + [tag for tag in tags if isinstance(tag, str)]
                ).casefold()
                if not any(term in searchable for term in terms):
                    continue
                found.append({
                    "source": SOURCE,
                    "source_listing_id": slug,
                    "original_url": url,
                    "title": title,
                    "company_name": _string(item.get("company_name")),
                    "location": location or None,
                    "published_at": _timestamp(item.get("created_at")),
                    "first_seen_at": fetched_at,
                    "last_seen_at": fetched_at,
                    "job_description": description,
                    "source_reference": url,
                })

            links = payload.get("links")
            # Follow only the response's documented next-page indicator, and
            # construct the next request locally so a returned URL cannot
            # redirect requests to another host.
            if not isinstance(links, Mapping) or not links.get("next"):
                break
            page += 1
        return found
