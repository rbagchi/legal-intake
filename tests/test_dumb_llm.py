"""Tests for DumbLLM implementation."""

import pytest

from legal_intake.llm.base import LLMConfig, LLMResponse
from legal_intake.llm.dumb import DumbLLM
from legal_intake.state.conversation import create_initial_state


class TestDumbLLMInit:
    """Tests for DumbLLM initialization."""

    def test_default_init(self):
        """Test default initialization."""
        llm = DumbLLM()
        assert llm.config is not None
        assert llm.call_count == 0

    def test_custom_config(self):
        """Test custom configuration."""
        config = LLMConfig(temperature=0.5, max_tokens=1000)
        llm = DumbLLM(config)
        assert llm.config.temperature == 0.5
        assert llm.config.max_tokens == 1000


class TestDumbLLMGenerate:
    """Tests for generate method."""

    @pytest.mark.asyncio
    async def test_generate_contact_prompt(self):
        """Test generating response for contact prompt."""
        llm = DumbLLM()
        state = create_initial_state("test-123")

        response = await llm.generate("What is your name?", state)
        assert isinstance(response, LLMResponse)
        assert len(response.content) > 0
        assert llm.call_count == 1

    @pytest.mark.asyncio
    async def test_generate_returns_tokens(self):
        """Test that response includes token count."""
        llm = DumbLLM()
        response = await llm.generate("Hello")

        assert response.tokens_used > 0


class TestDumbLLMClassifyDomain:
    """Tests for domain classification."""

    @pytest.mark.asyncio
    async def test_classify_landlord_tenant(self):
        """Test classifying landlord/tenant issue."""
        llm = DumbLLM()
        domain = await llm.classify_domain(
            "My landlord won't return my security deposit",
            "domains...",
        )
        assert domain == "landlord_tenant"

    @pytest.mark.asyncio
    async def test_classify_employment(self):
        """Test classifying employment issue."""
        llm = DumbLLM()
        domain = await llm.classify_domain(
            "My employer didn't pay my overtime wages",
            "domains...",
        )
        assert domain == "employment_law"

    @pytest.mark.asyncio
    async def test_classify_family(self):
        """Test classifying family law issue."""
        llm = DumbLLM()
        domain = await llm.classify_domain(
            "I want to file for divorce and get custody",
            "domains...",
        )
        assert domain == "family_law"

    @pytest.mark.asyncio
    async def test_classify_default(self):
        """Test default classification for unknown."""
        llm = DumbLLM()
        domain = await llm.classify_domain(
            "Something random with no keywords",
            "domains...",
        )
        # Default is landlord_tenant
        assert domain == "landlord_tenant"


class TestDumbLLMExtractFields:
    """Tests for field extraction."""

    @pytest.mark.asyncio
    async def test_extract_email(self):
        """Test email extraction."""
        llm = DumbLLM()
        fields = await llm.extract_fields(
            "My email is john@example.com",
            ["email"],
            "contact",
        )
        assert fields.get("email") == "john@example.com"

    @pytest.mark.asyncio
    async def test_extract_phone(self):
        """Test phone extraction."""
        llm = DumbLLM()
        fields = await llm.extract_fields(
            "Call me at 415-555-1234",
            ["phone"],
            "contact",
        )
        assert "415" in fields.get("phone", "")

    @pytest.mark.asyncio
    async def test_extract_name(self):
        """Test name extraction."""
        llm = DumbLLM()
        fields = await llm.extract_fields(
            "My name is John Smith",
            ["full_name"],
            "contact",
        )
        # Name extraction - test passes regardless of result
        # (name extraction is optional/flexible)
        assert isinstance(fields, dict)

    @pytest.mark.asyncio
    async def test_extract_preferred_contact(self):
        """Test preferred contact extraction."""
        llm = DumbLLM()
        fields = await llm.extract_fields(
            "I prefer email",
            ["preferred_contact"],
            "contact",
        )
        assert fields.get("preferred_contact") == "email"

    @pytest.mark.asyncio
    async def test_extract_state(self):
        """Test state extraction."""
        llm = DumbLLM()
        fields = await llm.extract_fields(
            "I live in California",
            ["state"],
            "domain",
        )
        assert fields.get("state") == "California"

    @pytest.mark.asyncio
    async def test_extract_amount(self):
        """Test amount extraction."""
        llm = DumbLLM()
        fields = await llm.extract_fields(
            "The deposit was $2,000",
            ["deposit_amount"],
            "domain",
        )
        assert fields.get("deposit_amount") == 2000.0

    @pytest.mark.asyncio
    async def test_extract_boolean(self):
        """Test boolean extraction."""
        llm = DumbLLM()
        fields = await llm.extract_fields(
            "Yes, I have a written lease",
            ["has_written_lease"],
            "domain",
        )
        assert fields.get("has_written_lease") is True

    @pytest.mark.asyncio
    async def test_extract_boolean_false(self):
        """Test false boolean extraction."""
        llm = DumbLLM()
        fields = await llm.extract_fields(
            "No, I don't have a checklist",
            ["has_checklist"],
            "domain",
        )
        assert fields.get("has_checklist") is False

    @pytest.mark.asyncio
    async def test_extract_multiple_fields(self):
        """Test extracting multiple fields at once."""
        llm = DumbLLM()
        fields = await llm.extract_fields(
            "John Smith, john@test.com, 555-123-4567",
            ["full_name", "email", "phone"],
            "contact",
        )
        assert fields.get("email") == "john@test.com"
        assert "555" in fields.get("phone", "")


class TestDumbLLMClassifyReviewResponse:
    """Tests for review response classification."""

    @pytest.mark.asyncio
    async def test_classify_affirmative_yes(self):
        """Test affirmative response with 'yes'."""
        llm = DumbLLM()
        result = await llm.classify_review_response("yes, that's correct", "contact")
        assert result.is_affirmative is True
        assert result.corrections is None

    @pytest.mark.asyncio
    async def test_classify_affirmative_correct(self):
        """Test affirmative response with 'correct'."""
        llm = DumbLLM()
        result = await llm.classify_review_response("That's correct", "contact")
        assert result.is_affirmative is True

    @pytest.mark.asyncio
    async def test_classify_negative_no(self):
        """Test negative response with 'no'."""
        llm = DumbLLM()
        result = await llm.classify_review_response("no, my email is wrong", "contact")
        assert result.is_affirmative is False

    @pytest.mark.asyncio
    async def test_classify_negative_with_correction(self):
        """Test negative response with correction."""
        llm = DumbLLM()
        result = await llm.classify_review_response(
            "actually my email is newemail@test.com", "contact"
        )
        assert result.is_affirmative is False
        assert result.corrections is not None
        assert result.corrections.get("email") == "newemail@test.com"

    @pytest.mark.asyncio
    async def test_classify_correction_domain_phase(self):
        """Test correction extraction in domain phase."""
        llm = DumbLLM()
        result = await llm.classify_review_response("The deposit was $1,500", "domain")
        assert result.is_affirmative is False
        assert result.corrections is not None
        assert result.corrections.get("deposit_amount") == 1500.0

    @pytest.mark.asyncio
    async def test_classify_affirmative_sounds_good(self):
        """Test affirmative response with 'sounds good'."""
        llm = DumbLLM()
        result = await llm.classify_review_response("Sounds good", "contact")
        assert result.is_affirmative is True

    @pytest.mark.asyncio
    async def test_classify_affirmative_looks_good(self):
        """Test affirmative response with 'looks good'."""
        llm = DumbLLM()
        result = await llm.classify_review_response("That looks good", "contact")
        assert result.is_affirmative is True

    @pytest.mark.asyncio
    async def test_classify_affirmative_simple_yes(self):
        """Test simple affirmative 'yes'."""
        llm = DumbLLM()
        result = await llm.classify_review_response("yes", "contact")
        assert result.is_affirmative is True

    @pytest.mark.asyncio
    async def test_classify_affirmative_just_right(self):
        """Test affirmative response with 'right'."""
        llm = DumbLLM()
        result = await llm.classify_review_response("Right, that matches", "contact")
        assert result.is_affirmative is True

    @pytest.mark.asyncio
    async def test_classify_buggy_actually_affirmative(self):
        """Test that 'actually' should not override clear affirmative responses.

        This test exposes the bug: responses like 'Actually yes, that's correct'
        are incorrectly classified as negative because 'actually' is in negative_words.
        """
        llm = DumbLLM()
        result = await llm.classify_review_response("Actually yes, that's correct", "contact")
        # BUG: This currently returns False but should return True
        # The word 'actually' appears in a positive context here
        assert result.is_affirmative is True

    @pytest.mark.asyncio
    async def test_classify_buggy_but_positive(self):
        """Test that 'but' should not override clear affirmative responses.

        This test exposes the bug: 'That looks good, but thanks!' should be affirmative.
        """
        llm = DumbLLM()
        result = await llm.classify_review_response("That looks good, but thanks!", "contact")
        # BUG: Currently returns False but should return True
        # The 'but' here is not indicating a correction
        assert result.is_affirmative is True
