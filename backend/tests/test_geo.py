import fakeredis
import fakeredis.aioredis
import pytest

from userbot_stand.services import geo, queue


@pytest.fixture(autouse=True)
def _patch_redis(monkeypatch):
    fake = fakeredis.aioredis.FakeRedis(
        server=fakeredis.FakeServer(), decode_responses=True
    )
    monkeypatch.setattr(queue, "_redis", fake, raising=False)
    monkeypatch.setattr(queue, "get_redis", lambda: fake)
    yield


def test_phone_to_country_us() -> None:
    assert geo.phone_to_country("+15551234567") == "US"


def test_phone_to_country_ru() -> None:
    assert geo.phone_to_country("+79161234567") == "RU"


def test_phone_to_country_de() -> None:
    assert geo.phone_to_country("+491701234567") == "DE"


def test_phone_to_country_longer_prefix_wins() -> None:
    """+380… (UA) must not match +3 (no such single-digit code)."""
    assert geo.phone_to_country("+380501234567") == "UA"


def test_phone_to_country_strips_non_digits() -> None:
    assert geo.phone_to_country("(+44) 20-7946-0958") == "GB"


def test_phone_to_country_unknown_prefix_returns_none() -> None:
    # "999" is not in the lookup table.
    assert geo.phone_to_country("+99912345") is None


@pytest.mark.asyncio
async def test_validate_proxy_match(monkeypatch) -> None:
    async def _fake_proxy(host: str) -> str:
        return "RU"

    monkeypatch.setattr(geo, "proxy_to_country", _fake_proxy)
    res = await geo.validate_proxy_for_phone("+79161234567", "proxy.example")
    assert res.matches is True
    assert res.phone_country == "RU" and res.proxy_country == "RU"
    assert res.reason == "match"


@pytest.mark.asyncio
async def test_validate_proxy_mismatch(monkeypatch) -> None:
    async def _fake_proxy(host: str) -> str:
        return "DE"

    monkeypatch.setattr(geo, "proxy_to_country", _fake_proxy)
    res = await geo.validate_proxy_for_phone("+79161234567", "proxy.example")
    assert res.matches is False
    assert res.reason == "country-mismatch"


@pytest.mark.asyncio
async def test_validate_proxy_undetermined(monkeypatch) -> None:
    """Unknown proxy country → fall back to allow (matches=True)."""
    async def _fake_proxy(host: str) -> str:
        return None

    monkeypatch.setattr(geo, "proxy_to_country", _fake_proxy)
    res = await geo.validate_proxy_for_phone("+79161234567", "anyhost")
    assert res.matches is True
    assert res.reason == "undetermined"


@pytest.mark.asyncio
async def test_proxy_to_country_uses_cache(monkeypatch) -> None:
    fake = queue.get_redis()
    await fake.set("geo:proxy:proxy.example", "PL")
    # No socket / httpx call expected because of cache hit.
    monkeypatch.setattr(geo.socket, "gethostbyname", lambda _: pytest.fail("network call"))
    assert await geo.proxy_to_country("proxy.example") == "PL"


@pytest.mark.asyncio
async def test_proxy_to_country_cached_none_marker(monkeypatch) -> None:
    fake = queue.get_redis()
    await fake.set("geo:proxy:dead.example", "__none__")
    monkeypatch.setattr(geo.socket, "gethostbyname", lambda _: pytest.fail("network call"))
    assert await geo.proxy_to_country("dead.example") is None


@pytest.mark.asyncio
async def test_proxy_to_country_dns_failure_caches_none(monkeypatch) -> None:
    import socket as _socket

    def _raise(_host: str):
        raise _socket.gaierror("nope")

    monkeypatch.setattr(geo.socket, "gethostbyname", _raise)
    assert await geo.proxy_to_country("nx.example") is None
    fake = queue.get_redis()
    cached = await fake.get("geo:proxy:nx.example")
    assert cached == "__none__"
