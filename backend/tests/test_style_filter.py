import pytest

from userbot_stand.services.style_filter import (
    StyleOptions,
    apply_style,
    apply_style_to_parts,
)


@pytest.mark.asyncio
async def test_strip_russian_greeting() -> None:
    assert apply_style("Здравствуйте! Согласен с автором.") == "Согласен с автором."


@pytest.mark.asyncio
async def test_strip_dobry_den() -> None:
    assert apply_style("Добрый день, рад участвовать.") == "рад участвовать."


@pytest.mark.asyncio
async def test_strip_uvazhaemy_line() -> None:
    """`уважаем…` strips the whole opening line; следующая строка остаётся."""
    out = apply_style("Уважаемый коллега\nспасибо за пост.")
    assert "Уважаемый" not in out
    assert "спасибо за пост." in out


@pytest.mark.asyncio
async def test_strip_english_hello() -> None:
    assert apply_style("Hello! Great post.") == "Great post."


@pytest.mark.asyncio
async def test_strip_as_an_ai_line() -> None:
    """`as an AI language model …` стирается до конца строки; вторая строка цела."""
    out = apply_style("As an AI language model, I can confirm.\nOtherwise it's fine.")
    assert "AI language model" not in out
    assert "Otherwise" in out


@pytest.mark.asyncio
async def test_strip_emoji_when_enabled() -> None:
    out = apply_style("привет 🚀✨!", StyleOptions(strip_emoji=True))
    assert "🚀" not in out and "✨" not in out
    assert "привет" in out


@pytest.mark.asyncio
async def test_keep_emoji_by_default() -> None:
    out = apply_style("text 🚀")
    assert "🚀" in out


@pytest.mark.asyncio
async def test_smart_lowercase_preserves_acronym() -> None:
    out = apply_style("Hello USA today", StyleOptions(strip_formal=False, lowercase=True))
    assert "USA" in out
    assert "hello" in out


@pytest.mark.asyncio
async def test_smart_lowercase_preserves_url() -> None:
    out = apply_style(
        "Visit Https://Example.COM/Page Today",
        StyleOptions(strip_formal=False, lowercase=True),
    )
    assert "Https://Example.COM/Page" in out


@pytest.mark.asyncio
async def test_apply_style_to_parts_drops_empty() -> None:
    parts = ["Здравствуйте!", "Согласен с автором.", ""]
    out = apply_style_to_parts(parts)
    assert out == ["Согласен с автором."]


@pytest.mark.asyncio
async def test_collapses_extra_whitespace() -> None:
    assert apply_style("foo    bar") == "foo bar"
