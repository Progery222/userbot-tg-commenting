"""Phone-vs-proxy geolocation sanity check.

* `phone_to_country` looks up the ISO-3166 alpha-2 code from the leading E.164 digits.
* `proxy_to_country` resolves the proxy host to an IP and asks ip-api.com (free tier)
  for the country. Result is cached in Redis for 7 days to keep call rate low.
* `validate_proxy_for_phone` returns (matches, phone_country, proxy_country, reason).
"""

from __future__ import annotations

import logging
import socket
from dataclasses import dataclass

import httpx

from userbot_stand.services import queue

logger = logging.getLogger(__name__)


# Sorted by prefix length (longest-first match wins).
# Only the most-used codes; extend on demand.
_PHONE_PREFIXES: list[tuple[str, str]] = sorted(
    [
        ("1", "US"),
        ("7", "RU"),
        ("20", "EG"),
        ("27", "ZA"),
        ("30", "GR"),
        ("31", "NL"),
        ("32", "BE"),
        ("33", "FR"),
        ("34", "ES"),
        ("39", "IT"),
        ("40", "RO"),
        ("44", "GB"),
        ("48", "PL"),
        ("49", "DE"),
        ("52", "MX"),
        ("54", "AR"),
        ("55", "BR"),
        ("57", "CO"),
        ("60", "MY"),
        ("61", "AU"),
        ("62", "ID"),
        ("63", "PH"),
        ("66", "TH"),
        ("81", "JP"),
        ("82", "KR"),
        ("84", "VN"),
        ("86", "CN"),
        ("90", "TR"),
        ("91", "IN"),
        ("92", "PK"),
        ("93", "AF"),
        ("94", "LK"),
        ("95", "MM"),
        ("98", "IR"),
        ("212", "MA"),
        ("213", "DZ"),
        ("234", "NG"),
        ("351", "PT"),
        ("352", "LU"),
        ("353", "IE"),
        ("354", "IS"),
        ("355", "AL"),
        ("370", "LT"),
        ("371", "LV"),
        ("372", "EE"),
        ("375", "BY"),
        ("380", "UA"),
        ("381", "RS"),
        ("420", "CZ"),
        ("421", "SK"),
        ("852", "HK"),
        ("886", "TW"),
        ("971", "AE"),
        ("972", "IL"),
        ("995", "GE"),
        ("996", "KG"),
        ("998", "UZ"),
    ],
    key=lambda p: -len(p[0]),
)


@dataclass(frozen=True)
class GeoMatch:
    matches: bool
    phone_country: str | None
    proxy_country: str | None
    reason: str


def phone_to_country(phone: str) -> str | None:
    digits = "".join(ch for ch in phone if ch.isdigit())
    for prefix, code in _PHONE_PREFIXES:
        if digits.startswith(prefix):
            return code
    return None


async def proxy_to_country(host: str) -> str | None:
    if not host:
        return None
    redis = queue.get_redis()
    cache_key = f"geo:proxy:{host}"
    cached = await redis.get(cache_key)
    if cached:
        return cached if cached not in ("__none__",) else None

    try:
        ip = socket.gethostbyname(host)
    except socket.gaierror:
        await redis.setex(cache_key, 3600, "__none__")
        return None

    country: str | None = None
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"http://ip-api.com/json/{ip}?fields=countryCode")
            if r.status_code == 200:
                data = r.json()
                code = data.get("countryCode")
                if isinstance(code, str) and len(code) == 2:
                    country = code
    except Exception as exc:
        logger.warning("ip-api lookup failed for %s (%s): %s", host, ip, exc)

    await redis.setex(cache_key, 7 * 24 * 3600, country or "__none__")
    return country


async def validate_proxy_for_phone(phone: str, proxy_host: str) -> GeoMatch:
    phone_country = phone_to_country(phone)
    proxy_country = await proxy_to_country(proxy_host)
    if phone_country is None or proxy_country is None:
        return GeoMatch(
            matches=True,  # cannot decide → don't block
            phone_country=phone_country,
            proxy_country=proxy_country,
            reason="undetermined",
        )
    matches = phone_country == proxy_country
    return GeoMatch(
        matches=matches,
        phone_country=phone_country,
        proxy_country=proxy_country,
        reason="match" if matches else "country-mismatch",
    )
