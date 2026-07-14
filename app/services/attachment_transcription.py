from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import settings


@dataclass(frozen=True)
class AttachmentTranscriptionResult:
    text: str | None
    source: str
    confidence: float | None = None


class AttachmentTranscriptionService:
    def transcribe(self, *, msg_type: str, payload: dict) -> AttachmentTranscriptionResult | None:
        if msg_type == "voice":
            voice = payload.get("voice") or {}
            text = (voice.get("recognition") or "").strip() or None
            if text:
                return AttachmentTranscriptionResult(text=text, source="voice_recognition")
        if msg_type == "image":
            image = payload.get("image") or {}
            text = (
                image.get("ocr_text")
                or image.get("recognition")
                or image.get("text")
                or ""
            ).strip() or None
            if text:
                return AttachmentTranscriptionResult(text=text, source="image_ocr")
        return None

    async def transcribe_media(
        self,
        *,
        msg_type: str,
        content: bytes,
        content_type: str,
    ) -> AttachmentTranscriptionResult | None:
        if msg_type == "image":
            return await self._ocr_image(content=content, content_type=content_type)
        return None

    async def _ocr_image(
        self,
        *,
        content: bytes,
        content_type: str,
    ) -> AttachmentTranscriptionResult | None:
        if not settings.ai_api_key or settings.ai_provider.lower() in {"", "mock", "none"}:
            return None
        if not content_type.startswith("image/"):
            return None
        image_url = f"data:{content_type};base64,{base64.b64encode(content).decode('ascii')}"
        payload: dict[str, Any] = {
            "model": settings.ai_model or _default_vision_model(),
            "temperature": 0,
            "max_tokens": 1000,
            "messages": [
                {
                    "role": "system",
                    "content": "你是物流图片OCR助手，只输出图片中的中文货源/车源文字，不解释。",
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "提取图片中的物流业务文字，保持换行。"},
                        {"type": "image_url", "image_url": {"url": image_url}},
                    ],
                },
            ],
        }
        response = httpx.post(
            f"{_ai_base_url()}/chat/completions",
            headers={"Authorization": f"Bearer {settings.ai_api_key}"},
            json=payload,
            timeout=30,
            trust_env=False,
        )
        response.raise_for_status()
        data = response.json()
        text = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )
        if not text:
            return None
        return AttachmentTranscriptionResult(text=text, source="image_ocr_ai")


def _ai_base_url() -> str:
    if settings.ai_provider.lower() == "deepseek":
        return "https://api.deepseek.com"
    return "https://api.openai.com/v1"


def _default_vision_model() -> str:
    if settings.ai_provider.lower() == "deepseek":
        return "deepseek-chat"
    return "gpt-4o-mini"
