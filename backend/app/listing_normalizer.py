"""Deterministic, in-memory canonicalization for job listing records."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


_OPTIONAL_FIELDS = ("company_name", "location", "published_at")
_TIMESTAMP_FIELDS = ("first_seen_at", "last_seen_at")


def normalize_and_deduplicate_listings(
    listings: Iterable[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Return first-seen canonical records without mutating inputs.

    Identity priority is source + stable source ID, then source + usable
    canonical original URL, then source + exact normalized title/company/
    location. Records without enough identity fields remain distinct.
    """
    canonical: list[dict[str, Any]] = []
    positions: dict[tuple[Any, ...], int] = {}

    for input_index, listing in enumerate(listings):
        if not isinstance(listing, Mapping):
            raise TypeError("Each listing must be a mapping")

        source = _normalize_source(listing.get("source"))
        source_listing_id = listing.get("source_listing_id")
        key = _identity_key(listing, source, source_listing_id, input_index)

        position = positions.get(key)
        if position is None:
            positions[key] = len(canonical)
            canonical.append(dict(listing))
            continue

        existing = canonical[position]
        _fill_optional_fields(existing, listing)
        _merge_timestamps(existing, listing)

    return canonical


def _identity_key(
    listing: Mapping[str, Any], source: str, source_listing_id: Any, input_index: int
) -> tuple[Any, ...]:
    if source_listing_id is not None:
        if not isinstance(source_listing_id, str):
            raise TypeError("source_listing_id must be a string or None")
        stable_id = source_listing_id.strip()
        if stable_id:
            return ("source_id", source, stable_id)

    original_url = listing.get("original_url")
    canonical_url = _canonical_url(original_url)
    if canonical_url is not None:
        return ("source_url", source, canonical_url)

    title = _normalize_text(listing.get("title"))
    company = _normalize_text(listing.get("company_name"))
    location = _normalize_text(listing.get("location"))
    if title and company and location:
        return ("source_text", source, title, company, location)

    # No usable ID, URL, or complete fallback tuple: never merge by guesswork.
    return ("unique", input_index)


def _normalize_source(value: Any) -> str:
    source = _normalize_text(value)
    if not source:
        raise ValueError("source must be a non-empty string")
    return source


def _normalize_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split()).casefold()


def _canonical_url(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip() or any(char.isspace() for char in value):
        return None

    try:
        parsed = urlsplit(value.strip())
        scheme = parsed.scheme.casefold()
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return None

    if scheme not in {"http", "https"} or not hostname:
        return None

    host = hostname.casefold()
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    if port is not None and not (
        (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    ):
        host = f"{host}:{port}"

    # Preserve any user-info exactly; only scheme and host are case-insensitive.
    user_info = ""
    if "@" in parsed.netloc:
        user_info = parsed.netloc.rsplit("@", 1)[0] + "@"
    netloc = user_info + host

    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/")
        if not path:
            path = "/"

    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    retained_pairs = [
        (key, item)
        for key, item in query_pairs
        if key.casefold() not in {"gclid", "fbclid"}
        and not key.casefold().startswith("utm_")
    ]
    query = urlencode(sorted(retained_pairs), doseq=True)
    return urlunsplit((scheme, netloc, path, query, ""))


def _fill_optional_fields(
    canonical: dict[str, Any], duplicate: Mapping[str, Any]
) -> None:
    for field in _OPTIONAL_FIELDS:
        current = canonical.get(field)
        incoming = duplicate.get(field)
        if _is_missing(current) and not _is_missing(incoming):
            canonical[field] = incoming


def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _merge_timestamps(
    canonical: dict[str, Any], duplicate: Mapping[str, Any]
) -> None:
    for field in _TIMESTAMP_FIELDS:
        current = canonical.get(field)
        incoming = duplicate.get(field)
        if current is None:
            if incoming is not None:
                canonical[field] = incoming
            continue
        if incoming is None:
            continue

        current_time = _timestamp_value(current, field)
        incoming_time = _timestamp_value(incoming, field)
        if field == "first_seen_at":
            if incoming_time < current_time:
                canonical[field] = incoming
        elif incoming_time > current_time:
            canonical[field] = incoming


def _timestamp_value(value: Any, field: str) -> datetime:
    if isinstance(value, datetime):
        timestamp = value
    elif isinstance(value, str):
        try:
            timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError(f"{field} must be an ISO-8601 timestamp") from error
    else:
        raise TypeError(f"{field} must be a datetime or ISO-8601 string")

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(timezone.utc)
