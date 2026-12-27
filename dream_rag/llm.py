"""DeepSeek LLM 客户端封装（OpenAI 兼容接口）。"""
from __future__ import annotations

from dataclasses import dataclass

from openai import OpenAI

from dream_rag import config


@dataclass
class LLMResponse:
    content: str
    prompt_tokens: int
    completion_tokens: int
    model: str


class DeepSeekClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        key = api_key if api_key is not None else config.DEEPSEEK_API_KEY
        if not key:
            raise ValueError("未设置 DEEPSEEK_API_KEY，请在项目根目录的 .env 中配置")
        self.client = OpenAI(
            api_key=key,
            base_url=base_url or config.DEEPSEEK_BASE_URL,
        )
        self.model = model or config.DEEPSEEK_MODEL

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = config.LLM_TEMPERATURE,
        max_tokens: int = config.LLM_MAX_TOKENS,
    ) -> LLMResponse:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        content = (response.choices[0].message.content or "").strip()
        usage = response.usage
        return LLMResponse(
            content=content,
            prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
            completion_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
            model=self.model,
        )
