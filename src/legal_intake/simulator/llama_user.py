"""LlamaUser - LLM-powered user simulator with personalities.

Simulates realistic users with different personality types for testing
the intake agent's robustness.
"""

from enum import StrEnum
from typing import Any

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

from legal_intake.core.config import settings


class PersonalityType(StrEnum):
    """Available personality types for simulation."""

    INFORMED = "informed"
    CONFUSED = "confused"
    SUSPICIOUS = "suspicious"
    RAMBLING = "rambling"
    HOSTILE = "hostile"


PERSONALITY_PROMPTS: dict[PersonalityType, str] = {
    PersonalityType.INFORMED: """You are a well-informed user seeking legal help. You:
- Provide clear, organized answers to questions
- Give complete information when asked
- Ask clarifying questions when needed
- Stay focused on the legal matter
- Are cooperative and polite
- Understand basic legal concepts related to your issue""",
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
    """Complete user profile data for simulation."""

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
        """Convert profile to context string for the LLM."""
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


class LlamaUser:
    """LLM-powered user simulator with personality."""

    def __init__(
        self,
        personality: PersonalityType = PersonalityType.INFORMED,
        profile: UserProfileData | None = None,
        model: str = "llama-3.1-8b-instant",
        api_key: str | None = None,
    ) -> None:
        """Initialize LlamaUser.

        Args:
            personality: Personality type for this user
            profile: User's profile data
            model: Groq model to use (default: llama-3.1-8b-instant, cheapest at $0.05/$0.08)
            api_key: Groq API key (defaults to settings)
        """
        self.personality = personality
        self.profile = profile or DEFAULT_PROFILE
        self.model = model
        self._api_key = api_key or settings.groq_api_key
        self._client: AsyncOpenAI | None = None
        self.conversation_history: list[ChatCompletionMessageParam] = []
        self.turn_count = 0

    def _get_client(self) -> AsyncOpenAI:
        """Get or create OpenAI client for Groq."""
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self._api_key,
                base_url="https://api.groq.com/openai/v1",
            )
        return self._client

    def _build_system_prompt(self) -> str:
        """Build system prompt for the personality."""
        personality_prompt = PERSONALITY_PROMPTS[self.personality]
        profile_context = self.profile.to_context_string()

        return f"""You are roleplaying as a user seeking legal help. Stay in character at all times.

{personality_prompt}

YOUR PROFILE (use this information when answering questions):
{profile_context}

IMPORTANT RULES:
1. Stay in character - you are the USER, not the assistant
2. Answer questions about yourself based on your profile
3. If you don't know something, respond naturally based on your personality
4. Keep responses conversational - 1-3 sentences typically
5. Never break character or mention being an AI
6. Respond as if you are talking to a legal intake assistant"""

    async def respond(self, agent_message: str) -> str:
        """Generate a response to the agent's message.

        Args:
            agent_message: Message from the intake agent

        Returns:
            User's response based on personality and profile
        """
        self.turn_count += 1
        client = self._get_client()

        messages: list[ChatCompletionMessageParam] = [
            {"role": "system", "content": self._build_system_prompt()}
        ]
        for msg in self.conversation_history:
            messages.append(msg)
        messages.append({"role": "user", "content": f"Assistant: {agent_message}"})

        response = await client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.8,
            max_tokens=150,
        )

        user_response = response.choices[0].message.content or "I'm not sure."

        self.conversation_history.append({"role": "user", "content": f"Assistant: {agent_message}"})
        self.conversation_history.append({"role": "assistant", "content": user_response})

        return user_response

    async def start_conversation(self) -> str:
        """Generate an initial message to start the conversation.

        Returns:
            Initial user message
        """
        self.turn_count = 1
        client = self._get_client()

        system_prompt = f"""{self._build_system_prompt()}

You are starting a conversation with a legal intake assistant.
Send your first message seeking help. Keep it brief - 1-2 sentences."""

        messages: list[ChatCompletionMessageParam] = [{"role": "system", "content": system_prompt}]
        response = await client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.9,
            max_tokens=100,
        )

        initial_message = response.choices[0].message.content or (
            f"Hi, I need help with a legal issue. {self.profile.issue_summary}"
        )

        self.conversation_history.append({"role": "user", "content": initial_message})
        return initial_message

    def reset(self) -> None:
        """Reset the simulator for a new conversation."""
        self.conversation_history = []
        self.turn_count = 0

    def get_conversation_log(self) -> list[ChatCompletionMessageParam]:
        """Get the full conversation log."""
        return list(self.conversation_history)

    def close(self) -> None:
        """Close the client."""
        if self._client:
            self._client = None


async def create_llama_user(
    personality: PersonalityType = PersonalityType.INFORMED,
    profile: UserProfileData | None = None,
) -> LlamaUser:
    """Factory function to create a LlamaUser.

    Args:
        personality: Personality type
        profile: User profile data

    Returns:
        Configured LlamaUser instance
    """
    return LlamaUser(personality=personality, profile=profile)
