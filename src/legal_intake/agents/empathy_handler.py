"""Empathy handler for legal intake conversations.

Provides empathetic responses based on detected emotional state.
Uses delegate pattern for better testability and composition.
"""

import logging
import random
from typing import Any

logger = logging.getLogger(__name__)


class EmpathyHandler:
    """Handles empathy detection and response generation."""

    DEFAULT_ACKNOWLEDGMENT_PATTERNS = [
        "I understand this must be a difficult time for you.",
        "Thank you for reaching out. I'm here to help you through this.",
        "I can hear the concern in your message, and I want you to know we're here to support you.",
    ]

    DEFAULT_VALIDATION_PATTERNS = [
        "That sounds really stressful.",
        "I can understand why you'd be worried about that.",
        "It's completely normal to feel overwhelmed in this situation.",
    ]

    DEFAULT_REASSURANCE_PATTERNS = [
        "You've taken the right first step by reaching out.",
        "We'll work through this together.",
        "Our team has helped many people in similar situations.",
    ]

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        """Initialize empathy handler with optional config.

        Args:
            config: Optional config dict or EmpathyFrameworkConfig with empathy patterns
        """
        self._last_emotion_type: str = ""
        self._acknowledgment_count: int = 0
        self._max_acknowledgments_per_conversation: int = 2

        framework = None
        if config:
            if isinstance(config, dict) and "empathy_framework" in config:
                framework = config["empathy_framework"]
            elif hasattr(config, "acknowledgment_patterns"):
                framework = config

        if framework:
            ack = getattr(framework, "acknowledgment_patterns", None)
            val = getattr(framework, "validation_patterns", None)
            reas = getattr(framework, "reassurance_patterns", None)
            max_ack = getattr(framework, "max_acknowledgments_per_conversation", None)
            self._acknowledgment_patterns = ack or self.DEFAULT_ACKNOWLEDGMENT_PATTERNS
            self._validation_patterns = val or self.DEFAULT_VALIDATION_PATTERNS
            if max_ack is not None:
                self._max_acknowledgments_per_conversation = max_ack
            self._reassurance_patterns = reas or self.DEFAULT_REASSURANCE_PATTERNS
        else:
            self._acknowledgment_patterns = self.DEFAULT_ACKNOWLEDGMENT_PATTERNS
            self._validation_patterns = self.DEFAULT_VALIDATION_PATTERNS
            self._reassurance_patterns = self.DEFAULT_REASSURANCE_PATTERNS

    def reset(self) -> None:
        """Reset state for new conversation."""
        self._last_emotion_type = ""
        self._acknowledgment_count = 0

    def detect_emotional_state(self, message: str, llm: Any | None = None) -> dict[str, bool]:
        """Detect emotional indicators in user message (sync fallback).

        Args:
            message: User's message text
            llm: Optional LLM for detection (not used in sync version)

        Returns:
            Dictionary of emotion types detected
        """
        detected: dict[str, bool] = {}
        message_lower = message.lower()

        indicators = {
            "stress": [
                "worried",
                "stressed",
                "anxious",
                "scared",
                "afraid",
                "nervous",
                "overwhelmed",
                "panicking",
            ],
            "urgency": [
                "urgent",
                "asap",
                "deadline",
                "soon",
                "immediately",
                "next month",
                "expiring",
            ],
            "frustration": [
                "frustrated",
                "angry",
                "tired of",
                "fed up",
                "won't",
                "refusing",
                "ignoring",
            ],
            "confusion": [
                "confused",
                "don't understand",
                "not sure",
                "don't know what",
                "overwhelmed",
                "don't know where",
            ],
            "crisis": [
                "emergency",
                "crisis",
                "desperate",
                "nowhere to go",
                "arrested",
                "first offense",
                "first time ever",
            ],
        }

        for emotion, keywords in indicators.items():
            if any(kw in message_lower for kw in keywords):
                detected[emotion] = True

        return detected

    async def detect_emotional_state_async(
        self, message: str, llm: Any | None = None
    ) -> dict[str, bool]:
        """Detect emotional indicators in user message using LLM (async).

        Args:
            message: User's message text
            llm: Optional LLM for detection

        Returns:
            Dictionary of emotion types detected
        """
        if llm and message:
            return await self._detect_with_llm_async(llm, message)
        return self.detect_emotional_state(message, None)

    async def _detect_with_llm_async(self, llm: Any, message: str) -> dict[str, bool]:
        """Detect emotional state using LLM."""
        examples = "stress (worried), urgency (urgent), frustration (angry), confusion (confused)"
        prompt = f"""Analyze this user message from a legal intake conversation.
Message: "{message}"
Identify emotions (respond with one per line, or "none"): {examples}"""

        try:
            response = await llm.generate(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            content_lower = content.lower()

            detected: dict[str, bool] = {}
            emotion_types = ["stress", "urgency", "frustration", "confusion", "crisis"]
            for emotion in emotion_types:
                if emotion in content_lower and "none" not in content_lower:
                    detected[emotion] = True
            return detected
        except Exception as e:
            logger.warning(f"Emotion detection failed: {e}")
            return {}

    def generate_acknowledgment(
        self,
        user_message: str,
        emotional_state: dict[str, bool],
        domain_context: str | None = None,
        turn_count: int = 0,
    ) -> str:
        """Generate empathetic acknowledgment.

        Args:
            user_message: User's message text
            emotional_state: Detected emotions
            domain_context: Legal domain (e.g., 'immigration')
            turn_count: Current turn number

        Returns:
            Empathetic acknowledgment text, or empty string if none needed
        """
        if self._acknowledgment_count >= self._max_acknowledgments_per_conversation:
            return ""

        if not emotional_state and not domain_context:
            return ""

        same_emotion_as_last = emotional_state.get(self._last_emotion_type, False)
        if same_emotion_as_last and self._acknowledgment_count > 0:
            return ""

        parts: list[str] = []

        if emotional_state.get("crisis"):
            parts.append(
                "I can hear that you're in a really difficult situation. "
                "I want you to know that you've taken an important step by "
                "reaching out, and we're here to help you through this."
            )
            self._last_emotion_type = "crisis"
            self._acknowledgment_count += 1
            return " ".join(parts)

        if emotional_state.get("stress"):
            parts.append(random.choice(self._acknowledgment_patterns))
            parts.append(random.choice(self._validation_patterns))
            self._last_emotion_type = "stress"
            self._acknowledgment_count += 1
            return " ".join(parts)

        if emotional_state.get("urgency"):
            parts.append(
                "I understand this feels urgent, and I'm going to help you as quickly as I can."
            )
            self._last_emotion_type = "urgency"
            self._acknowledgment_count += 1
            return " ".join(parts)

        if emotional_state.get("frustration"):
            parts.append(random.choice(self._validation_patterns))
            parts.append("Let me help you find a path forward.")
            self._last_emotion_type = "frustration"
            self._acknowledgment_count += 1
            return " ".join(parts)

        if emotional_state.get("confusion"):
            parts.append(
                "I know this can feel overwhelming - there's a lot to navigate "
                "in these situations. Don't worry, we'll take it step by step."
            )
            self._last_emotion_type = "confusion"
            self._acknowledgment_count += 1
            return " ".join(parts)

        if domain_context and turn_count <= 1:
            domain_name = domain_context.replace("_", " ").title()
            acknowledgment = (
                f"Thank you for reaching out about your {domain_name} matter. I'm here to help you."
            )
            self._last_emotion_type = "domain"
            self._acknowledgment_count += 1
            return acknowledgment

        return ""

    def blend_question_with_context(self, question: str, acknowledgment: str) -> str:
        """Blend acknowledgment and question naturally.

        Args:
            question: The question to ask
            acknowledgment: Empathetic acknowledgment

        Returns:
            Combined text
        """
        if acknowledgment:
            return f"{acknowledgment} {question}"
        return question
