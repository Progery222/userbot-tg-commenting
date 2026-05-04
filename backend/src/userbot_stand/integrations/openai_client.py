from openai import AsyncOpenAI

from userbot_stand.config import get_settings


class OpenAIDraftGenerator:
    def __init__(self) -> None:
        settings = get_settings()
        self.model = settings.openai_model
        self.client = AsyncOpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None

    async def generate(self, *, prompt_template: str, post_text: str, account_label: str) -> tuple[str, dict]:
        if not self.client:
            fallback = f"[stub draft for {account_label}] {post_text[:80]}".strip()
            return fallback, {"provider": "stub", "model": "none"}

        response = await self.client.responses.create(
            model=self.model,
            input=[
                {"role": "system", "content": prompt_template},
                {"role": "user", "content": f"Create a reply draft for post:\n{post_text}"},
            ],
        )
        text = response.output_text.strip()
        return text, {"provider": "openai", "model": self.model, "response_id": response.id}

