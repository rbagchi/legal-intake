"""LlamaUser - LLM-powered user simulator with personalities.

Simulates realistic users with different personality types for testing
the intake agent's robustness. Uses LiteLLM Router for rate limiting.
"""

import logging
from enum import StrEnum
from typing import Any

from litellm.router import Router

from legal_intake.core.config import settings

logger = logging.getLogger(__name__)


class PersonalityType(StrEnum):
    INFORMED = "informed"
    CONFUSED = "confused"
    SUSPICIOUS = "suspicious"
    RAMBLING = "rambling"
    HOSTILE = "hostile"


PERSONALITY_PROMPTS: dict[PersonalityType, str] = {
    PersonalityType.INFORMED: """You are a well-informed user seeking legal help. You:
- READ each question carefully and answer it DIRECTLY
- Provide clear, organized answers to questions
- Give complete information when asked
- If asked for your name, provide just your name
- If asked for email/phone, provide just that information
- Stay focused on answering what was asked
- Are cooperative and polite
- Understand basic legal concepts related to your issue
- When asked "Is this correct?", confirm or provide corrections clearly
- If something is correct, say "Yes, that's correct" or "That looks good"
- If something needs correction, say "No, actually..." and provide the correct info""",
    PersonalityType.CONFUSED: """You are a confused user who doesn't
understand the legal process. You:
- Often give incomplete or vague answers
- Ask "I don't know" or "What does that mean?" frequently
- Provide contradictory information sometimes
- Get easily distracted from the main topic
- Need multiple clarifications
- Use phrases like "I think" or "maybe" often""",
    PersonalityType.SUSPICIOUS: """You are a suspicious user, wary of sharing information. You:
- Question why information is needed
- Are reluctant to provide personal details
- Ask "Do I really have to tell you that?"
- Provide minimal answers unless pressed
- Express concern about privacy
- Ask about who will see this information""",
    PersonalityType.RAMBLING: """You are a user who tends to go off-topic and ramble. You:
- Give long, unfocused answers
- Include irrelevant personal details
- Tell tangential stories
- Have difficulty staying on topic
- Circle back to the same points repeatedly
- Use many words when few would suffice""",
    PersonalityType.HOSTILE: """You are a frustrated, hostile user upset about your situation. You:
- Express anger about your legal situation
- Make sarcastic or curt responses
- Complain about the process or questions
- Use ALL CAPS occasionally to show frustration
- Question the competence of those involved
- Are impatient with the intake process""",
}


class UserProfileData:
    def __init__(
        self,
        name: str = "Alex Johnson",
        email: str = "alex.johnson@email.com",
        phone: str = "555-234-5678",
        preferred_contact: str = "email",
        issue_summary: str = "",
        domain_answers: dict[str, Any] | None = None,
    ) -> None:
        self.name = name
        self.email = email
        self.phone = phone
        self.preferred_contact = preferred_contact
        self.issue_summary = issue_summary or (
            "My landlord is refusing to fix a serious plumbing issue. "
            "There's been no hot water for two weeks and they keep making excuses."
        )
        self.domain_answers = domain_answers or {
            "state": "California",
            "deposit_amount": "$1,800",
            "has_written_lease": "yes",
            "has_photos": "yes",
        }

    def to_context_string(self) -> str:
        lines = [
            f"Your name: {self.name}",
            f"Your email: {self.email}",
            f"Your phone: {self.phone}",
            f"Your preferred contact method: {self.preferred_contact}",
            f"Your legal issue: {self.issue_summary}",
        ]
        for key, value in self.domain_answers.items():
            lines.append(f"{key}: {value}")
        return "\n".join(lines)


DEFAULT_PROFILE = UserProfileData()

DEFAULT_USER_MODELS = {
    "nvidia": "meta/llama-4-scout-17b-16e-instruct",
    "groq": "meta-llama/llama-4-scout-17b-16e-instruct",
}


class LlamaUser:
    """LLM-powered user simulator with personality using LiteLLM Router."""

    def __init__(
        self,
        personality: PersonalityType = PersonalityType.INFORMED,
        profile: UserProfileData | None = None,
        model: str | None = None,
        provider: str = "nvidia",
        api_key: str | None = None,
    ) -> None:
        self.personality = personality
        self.profile = profile or DEFAULT_PROFILE
        self.provider = provider
        self.model = model or DEFAULT_USER_MODELS.get(provider, "moonshotai/kimi-k2-instruct")
        if api_key:
            self._api_key = api_key
        elif provider == "nvidia":
            self._api_key = settings.nvidia_api_key
        else:
            self._api_key = settings.groq_api_key

        self.conversation_history: list[dict[str, str]] = []
        self.turn_count = 0
        self._call_count = 0
        self._router: Router | None = None

        model_cfg = self._build_model_list()[0]["litellm_params"]
        logger.info(
            f"[USER_SIM] Init: provider={provider}, model={self.model}, full={model_cfg['model']}"
        )

    def _build_model_list(self) -> list[dict[str, Any]]:
        rpm = settings.rate_limit_per_minute

        if self.provider == "groq":
            return [
                {
                    "model_name": "default",
                    "litellm_params": {
                        "model": f"groq/{self.model}",
                        "api_key": self._api_key,
                        "rpm": rpm,
                    },
                }
            ]
        elif self.provider == "nvidia":
            return [
                {
                    "model_name": "default",
                    "litellm_params": {
                        "model": f"nvidia_nim/{self.model}",
                        "api_key": self._api_key,
                        "rpm": rpm,
                    },
                }
            ]
        else:
            return [
                {
                    "model_name": "default",
                    "litellm_params": {
                        "model": self.model,
                        "api_key": self._api_key,
                        "rpm": rpm,
                    },
                }
            ]

    def _get_router(self) -> Router:
        if self._router is None:
            self._router = Router(
                model_list=self._build_model_list(),
                routing_strategy="simple-shuffle",
                num_retries=3,
                retry_after=10,
                set_verbose=False,
            )
            # Prevent callback accumulation
            self._router.callbacks = []
        return self._router

    def _build_system_prompt(self) -> str:
        personality_prompt = PERSONALITY_PROMPTS[self.personality]
        profile_context = self.profile.to_context_string()

        return f"""You are roleplaying as a user seeking legal help. Stay in character at all times.

{personality_prompt}

YOUR PROFILE (use this information when answering questions):
{profile_context}

CRITICAL - HOW TO RESPOND:
- READ the agent's question CAREFULLY
- Answer the SPECIFIC question being asked
- If asked for your NAME, respond with just your name
- If asked for EMAIL, respond with just your email  
- If asked for PHONE, respond with just your phone number
- If asked "Is this correct?", respond "Yes, that's correct" or "No, actually..." with correction
- If asked about a LEASE, respond "yes" or "no"
- If asked about a DEPOSIT AMOUNT, provide the amount from your profile
- If asked about STATE, provide the state from your profile
- If asked about PHOTOS/EVIDENCE, respond "yes" or "no"
- If asked about FORWARDING ADDRESS, respond "yes" or "no"
- DO NOT ask questions back to the agent - only ANSWER what they ask
- DO NOT provide information they haven't asked for yet
- DO NOT repeat your legal issue unless they ask about it

IMPORTANT RULES:
1. Stay in character - you are the USER seeking help, not an assistant
2. The agent asks questions - YOU answer them, never ask questions
3. If the agent doesn't ask a direct question but implies they need info,
   wait for their actual question
4. Keep responses brief and direct - answer only what was asked
5. Never break character or mention being an AI
6. NEVER generate a question - only generate answers to questions"""

    async def _call_llm(self, messages: list[dict[str, str]], temperature: float = 0.8) -> str:
        self._call_count += 1
        call_id = self._call_count

        router = self._get_router()
        model_info = router.model_list[0] if router.model_list else {}
        full_model = model_info.get("litellm_params", {}).get("model", "unknown")

        logger.info(
            f"[USER_SIM #{call_id}] calling: provider={self.provider}, "
            f"model={self.model}, full={full_model}"
        )

        response = await router.acompletion(  # ty: ignore[no-matching-overload]
            model="default",
            messages=messages,
            temperature=temperature,
            max_tokens=150,
        )

        content = response.choices[0].message.content or ""
        logger.info(f"[USER_SIM #{call_id}] Success: {len(content)} chars")
        return content

    def _detect_question_type(self, text: str) -> str | None:
        """Detect what the agent is asking for. Returns question type or None."""
        text_lower = text.lower()

        # Check for review/confirmation FIRST - these are the most common
        if any(
            phrase in text_lower
            for phrase in [
                "is this correct",
                "is everything correct",
                "make any changes",
                "would you like to revise",
                "review your",
                "review the information",
                "correct, or would",
                "correct?",
            ]
        ):
            return "confirm"

        # Check for name questions
        if "full name" in text_lower or ("may i have" in text_lower and "name" in text_lower):
            return "name"
        if "name?" in text_lower and len(text) < 50:
            return "name"

        # Check for email questions
        if "email" in text_lower and "reach" in text_lower:
            return "email"
        if "email?" in text_lower and len(text) < 50:
            return "email"

        # Check for phone questions
        if ("phone" in text_lower or "number" in text_lower) and (
            "good" in text_lower or "best" in text_lower
        ):
            return "phone"
        if "phone?" in text_lower and len(text) < 50:
            return "phone"

        # Check for preferred contact
        if "prefer" in text_lower and "contact" in text_lower:
            return "preferred"

        # Check for issue description
        if "describe" in text_lower or "what happened" in text_lower or "legal issue" in text_lower:
            return "issue"

        # Check for state
        if "state" in text_lower and "which state" in text_lower:
            return "state"

        # Check for written lease
        if "written lease" in text_lower or "lease agreement" in text_lower:
            return "written_lease"

        # Check for deposit amount
        if "security deposit" in text_lower or "deposit amount" in text_lower:
            return "deposit_amount"

        # Check for forwarding address
        if "forwarding address" in text_lower:
            return "forwarding_address"

        # Check for photos
        if "photo" in text_lower:
            return "photos"

        # Check for date
        if "date" in text_lower and "when" in text_lower:
            return "date"

        # Check for confirmation (fallback)
        if "correct" in text_lower or "agree" in text_lower:
            return "confirm"

        # Check for "need to gather" / "specific details" / "need some info" patterns
        # These are NOT questions - user should acknowledge
        if any(
            phrase in text_lower
            for phrase in [
                "need to gather",
                "specific details",
                "specific information",
                "need some details",
                "need more information",
                "gather some",
                "collect some",
            ]
        ):
            return "acknowledge_gathering"

        return None

    def _get_deterministic_response(self, question_type: str) -> str | None:
        """Get deterministic response based on question type."""
        if question_type == "name":
            return self.profile.name
        if question_type == "email":
            return self.profile.email
        if question_type == "phone":
            return self.profile.phone
        if question_type == "preferred":
            return self.profile.preferred_contact
        if question_type == "issue":
            return self.profile.issue_summary.split(".")[0] + "."
        if question_type == "state":
            return self.profile.domain_answers.get("state", "California")
        if question_type == "date":
            return self.profile.domain_answers.get("incident_date", "December 15, 2024")
        if question_type == "confirm":
            return "Yes, that's correct."

        # Domain-specific questions - extract from domain_answers
        if question_type == "written_lease":
            val = self.profile.domain_answers.get("has_written_lease", "")
            return "yes" if val and val.lower().startswith("y") else "no"
        if question_type == "deposit_amount":
            return self.profile.domain_answers.get("deposit_amount", "$2,000")
        if question_type == "forwarding_address":
            val = self.profile.domain_answers.get("has_forwarding_address", "")
            return "yes" if val and val.lower().startswith("y") else "no"
        if question_type == "photos":
            val = self.profile.domain_answers.get("has_photos", "")
            return "yes" if val and val.lower().startswith("y") else "no"
        if question_type == "acknowledge_gathering":
            return "Sure, what do you need to know?"

        return None

    async def respond(self, agent_message: str) -> str:
        self.turn_count += 1

        # Try deterministic response first - detect question type
        question_type = self._detect_question_type(agent_message)
        if question_type:
            det_response = self._get_deterministic_response(question_type)
            if det_response:
                self.conversation_history.append({"role": "assistant", "content": agent_message})
                self.conversation_history.append({"role": "user", "content": det_response})
                return det_response

        # Fall back to LLM for complex questions
        messages: list[dict[str, str]] = [
            {"role": "system", "content": self._build_system_prompt()}
        ]
        for msg in self.conversation_history:
            messages.append(msg)
        messages.append({"role": "user", "content": agent_message})

        try:
            user_response = await self._call_llm(messages, temperature=0.8)
            self.conversation_history.append({"role": "assistant", "content": agent_message})
            self.conversation_history.append({"role": "user", "content": user_response})
            return user_response
        except Exception as e:
            logger.error(f"[LlamaUser] Error: {e}")
            return "I'm not sure."

    async def start_conversation(self, agent_cta: str | None = None) -> str:
        self.turn_count = 1

        # If agent sent a CTA (question), respond directly to it using deterministic detection
        if agent_cta:
            question_type = self._detect_question_type(agent_cta)
            if question_type:
                det_response = self._get_deterministic_response(question_type)
                if det_response:
                    return det_response
                # Fall through to default greeting if we couldn't determine response

        # Default: brief greeting
        return "Hi, I need some legal help."

    def reset(self) -> None:
        self.conversation_history = []
        self.turn_count = 0

    def get_conversation_log(self) -> list[dict[str, str]]:
        return list(self.conversation_history)

    def close(self) -> None:
        self._router = None


async def create_llama_user(
    personality: PersonalityType = PersonalityType.INFORMED,
    profile: UserProfileData | None = None,
) -> LlamaUser:
    return LlamaUser(personality=personality, profile=profile)
