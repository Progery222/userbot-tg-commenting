import hashlib
import json
import logging
import struct

from openai import AsyncOpenAI

from userbot_stand.config import get_settings

logger = logging.getLogger(__name__)


class OpenAIDraftGenerator:
    def __init__(self) -> None:
        settings = get_settings()
        self.model = settings.openai_model
        self.client = AsyncOpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None

    async def generate(
        self,
        *,
        prompt_template: str,
        post_text: str,
        account_label: str,
        relevant_memory: list[str] | None = None,
        recent_dialog: list[dict[str, str]] | None = None,
    ) -> tuple[str, dict]:
        if not self.client:
            fallback = f"[stub draft for {account_label}] {post_text[:80]}".strip()
            return fallback, {"provider": "stub", "model": "none"}

        system_prompt = prompt_template
        if relevant_memory:
            joined = "\n- ".join(relevant_memory)
            system_prompt = (
                f"{prompt_template}\n\n"
                f"Релевантный контекст из памяти аккаунта (используй чтобы быть"
                f" последовательным, не цитируй дословно):\n- {joined}"
            )

        user_blocks: list[dict[str, str]] = []
        if recent_dialog:
            buffer_lines = "\n".join(
                f"{m.get('role', 'user')}: {m.get('text', '')}" for m in recent_dialog
            )
            user_blocks.append(
                {
                    "role": "user",
                    "content": f"Недавние сообщения этого аккаунта (для тона):\n{buffer_lines}",
                }
            )
        user_blocks.append(
            {"role": "user", "content": f"Create a reply draft for post:\n{post_text}"}
        )

        response = await self.client.responses.create(
            model=self.model,
            input=[{"role": "system", "content": system_prompt}, *user_blocks],
        )
        text = response.output_text.strip()
        meta = {
            "provider": "openai",
            "model": self.model,
            "response_id": response.id,
            "memory_used": len(relevant_memory or []),
            "dialog_used": len(recent_dialog or []),
        }
        return text, meta


_MULTI_REPLY_INSTRUCTION = (
    "Return STRICTLY a JSON object with a single key `parts` whose value is an array "
    "of 1 to 3 short message strings. Each string is one chat message; together they "
    "form your reply. Do not include any keys other than `parts`. Use natural casual "
    "writing — one short thought per part, no emoji unless asked, no formal greetings."
)


async def generate_multi_reply(
    *,
    prompt_template: str,
    user_text: str,
    relevant_memory: list[str] | None = None,
    recent_dialog: list[dict[str, str]] | None = None,
    max_parts: int = 3,
) -> tuple[list[str], dict]:
    """Ask the LLM for a JSON array of 1..max_parts reply chunks.

    Falls back to a single-string reply if no API key is configured or the model
    answer cannot be parsed as the expected JSON shape.
    """
    settings = get_settings()
    if not settings.openai_api_key:
        return ([f"[stub multi-reply] {user_text[:80]}".strip()], {"provider": "stub"})

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    system_prompt = f"{prompt_template}\n\n{_MULTI_REPLY_INSTRUCTION}"
    if relevant_memory:
        joined = "\n- ".join(relevant_memory)
        system_prompt += f"\n\nMemory context:\n- {joined}"

    user_blocks: list[dict[str, str]] = []
    if recent_dialog:
        buf = "\n".join(
            f"{m.get('role', 'user')}: {m.get('text', '')}" for m in recent_dialog
        )
        user_blocks.append({"role": "user", "content": f"Recent messages:\n{buf}"})
    user_blocks.append({"role": "user", "content": user_text})

    response = await client.responses.create(
        model=settings.openai_model,
        input=[{"role": "system", "content": system_prompt}, *user_blocks],
    )
    raw = response.output_text.strip()
    parts: list[str] = []
    try:
        data = json.loads(raw)
        candidate = data.get("parts") if isinstance(data, dict) else None
        if isinstance(candidate, list):
            parts = [str(p).strip() for p in candidate if str(p).strip()]
    except json.JSONDecodeError:
        pass
    if not parts:
        parts = [raw]
    parts = parts[:max_parts]
    try:
        from userbot_stand.services.style_filter import (
            apply_style_to_parts,
            StyleOptions,
        )

        parts = apply_style_to_parts(parts, StyleOptions(strip_formal=True))
    except Exception:
        pass
    meta = {
        "provider": "openai",
        "model": settings.openai_model,
        "response_id": response.id,
        "parts": len(parts),
    }
    return parts, meta


class OpenAIEmbeddingClient:
    """Wraps OpenAI embeddings; falls back to deterministic hash-vector stub without API key."""

    def __init__(self) -> None:
        settings = get_settings()
        self.model = settings.openai_embedding_model
        self.dim = settings.openai_embedding_dim
        self.client = AsyncOpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None

    async def embed(self, text: str) -> list[float]:
        if not text:
            return [0.0] * self.dim
        if self.client is None:
            return _hash_stub_vector(text, self.dim)
        try:
            response = await self.client.embeddings.create(model=self.model, input=text)
            return list(response.data[0].embedding)
        except Exception as exc:
            logger.warning("Embedding API failed (%s); using hash stub", exc)
            return _hash_stub_vector(text, self.dim)


def _hash_stub_vector(text: str, dim: int) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    chunks = (digest * ((dim * 4 // len(digest)) + 1))[: dim * 4]
    floats = struct.unpack(f"{dim}f", chunks)
    norm = sum(v * v for v in floats) ** 0.5 or 1.0
    return [v / norm for v in floats]

