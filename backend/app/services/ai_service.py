"""
AI Service — generates review responses using Claude (primary) and OpenAI (fallback).
Supports formal and friendly tones in Russian/Kazakh/English.
"""

import time
import logging
from typing import Literal

import anthropic
import openai

from app.core.config import settings
from app.schemas.response import AIVariant

logger = logging.getLogger(__name__)

# Prompt templates per sentiment and tone
SYSTEM_PROMPT = """You are an expert review response writer for restaurants in Kazakhstan.
You write responses in Russian (unless the review is in another language, then match it).

RULES:
- Address the reviewer by first name
- Acknowledge specific points they mentioned
- Keep responses 50-150 words
- Sound natural and human, never generic or templated
- Include the business name naturally
- For negative reviews: be empathetic, apologize, offer solution
- For positive reviews: express genuine gratitude, invite back
- For neutral reviews: thank for feedback, acknowledge areas to improve
- Never be defensive or dismissive
- {tone_instruction}
- {custom_instructions}
"""

TONE_INSTRUCTIONS = {
    "formal": "Use formal, professional language. Address reviewer with 'Уважаемый(ая)'. No emojis.",
    "friendly": "Use warm, friendly language. First name only. Emojis are OK (1-2 max). Be conversational.",
}


class AIService:
    def __init__(self):
        self.claude_client = None
        self.openai_client = None

        if settings.ANTHROPIC_API_KEY:
            self.claude_client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        if settings.OPENAI_API_KEY:
            self.openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    def _build_system_prompt(self, tone: str, custom_instructions: str = "") -> str:
        return SYSTEM_PROMPT.format(
            tone_instruction=TONE_INSTRUCTIONS.get(tone, TONE_INSTRUCTIONS["friendly"]),
            custom_instructions=f"Additional instructions: {custom_instructions}" if custom_instructions else "",
        )

    def _build_user_prompt(
        self,
        review_text: str,
        reviewer_name: str,
        rating: float,
        business_name: str,
        sentiment: str,
        variant_hint: str = "",
    ) -> str:
        return f"""Write a response to this Google review.

Business: {business_name}
Reviewer: {reviewer_name}
Rating: {rating}/5 stars
Sentiment: {sentiment}
Review text: "{review_text}"

{variant_hint}
Write ONLY the response text, nothing else."""

    async def _generate_claude(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """Generate response using Claude."""
        if not self.claude_client:
            raise RuntimeError("Anthropic API key not configured")

        response = await self.claude_client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=500,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return response.content[0].text.strip()

    async def _generate_openai(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """Generate response using OpenAI."""
        if not self.openai_client:
            raise RuntimeError("OpenAI API key not configured")

        response = await self.openai_client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            max_tokens=500,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return response.choices[0].message.content.strip()

    async def generate_responses(
        self,
        review_text: str,
        reviewer_name: str,
        rating: float,
        business_name: str,
        sentiment: str,
        tone: Literal["formal", "friendly"] = "friendly",
        ai_provider: Literal["claude", "openai", "auto"] = "auto",
        custom_instructions: str = "",
    ) -> tuple[list[AIVariant], int]:
        """
        Generate 3 response variants.
        Returns (variants, generation_time_ms).

        Strategy:
          - auto: 2 Claude variants + 1 OpenAI variant
          - claude: 3 Claude variants
          - openai: 3 OpenAI variants

        Falls back to the other provider on failure.
        """
        start = time.monotonic()
        system_prompt = self._build_system_prompt(tone, custom_instructions)
        variants: list[AIVariant] = []

        variant_hints = [
            "Write a standard professional response.",
            "Write an alternative response with a slightly different approach and wording.",
            "Write a creative, unique response that stands out.",
        ]

        if ai_provider == "auto":
            plan = [
                ("claude", variant_hints[0]),
                ("claude", variant_hints[1]),
                ("openai", variant_hints[2]),
            ]
        elif ai_provider == "claude":
            plan = [("claude", h) for h in variant_hints]
        else:
            plan = [("openai", h) for h in variant_hints]

        for idx, (provider, hint) in enumerate(plan):
            user_prompt = self._build_user_prompt(
                review_text, reviewer_name, rating, business_name, sentiment, hint
            )
            try:
                if provider == "claude":
                    text = await self._generate_claude(system_prompt, user_prompt)
                else:
                    text = await self._generate_openai(system_prompt, user_prompt)

                variants.append(AIVariant(
                    text=text,
                    provider=provider,
                    variant_number=idx + 1,
                ))
            except Exception as e:
                logger.warning(f"AI generation failed for {provider}: {e}")
                # Fallback to the other provider
                fallback = "openai" if provider == "claude" else "claude"
                try:
                    if fallback == "claude":
                        text = await self._generate_claude(system_prompt, user_prompt)
                    else:
                        text = await self._generate_openai(system_prompt, user_prompt)

                    variants.append(AIVariant(
                        text=text,
                        provider=fallback,
                        variant_number=idx + 1,
                    ))
                except Exception as e2:
                    logger.error(f"Fallback AI generation also failed: {e2}")
                    # Skip this variant
                    continue

        elapsed_ms = int((time.monotonic() - start) * 1000)
        return variants, elapsed_ms


# Singleton
ai_service = AIService()
