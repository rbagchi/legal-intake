"""Tests for DumbUser simulator."""

from legal_intake.simulator.dumb_user import (
    DEFAULT_USER,
    DumbUser,
    ScriptedUser,
    UserProfile,
)


class TestDumbUser:
    """Tests for DumbUser."""

    def test_default_init(self):
        """Test default initialization."""
        user = DumbUser()
        assert user.contact_answers["full_name"] == "John Smith"
        assert user.issue_description != ""
        assert user.confirm_domain is True

    def test_custom_init(self):
        """Test custom initialization."""
        user = DumbUser(
            contact_answers={"full_name": "Jane Doe", "email": "jane@test.com"},
            issue_description="Custom issue",
            confirm_domain=False,
        )
        assert user.contact_answers["full_name"] == "Jane Doe"
        assert user.issue_description == "Custom issue"
        assert user.confirm_domain is False

    def test_respond_to_contact_question(self):
        """Test responding to contact phase questions."""
        user = DumbUser()
        response = user.respond_to_question(
            "May I have your full name?",
            ["full_name", "email", "phone", "preferred_contact"],
        )
        assert response == "John Smith"
        assert "full_name" in user.answered_fields

    def test_respond_to_second_question(self):
        """Test responding to second question."""
        user = DumbUser()
        user.respond_to_question("Name?", ["full_name"])
        response = user.respond_to_question("Email?", ["email", "phone"])
        assert response == "john@example.com"

    def test_respond_to_issue_question(self):
        """Test responding to issue description request."""
        user = DumbUser()
        user.answered_fields = {"full_name", "email", "phone", "preferred_contact"}
        response = user.respond_to_question(
            "Describe your issue",
            ["issue_summary"],
        )
        assert "landlord" in response.lower() or "deposit" in response.lower()

    def test_respond_to_domain_confirmation(self):
        """Test responding to domain confirmation."""
        user = DumbUser(confirm_domain=True)
        user.answered_fields = {
            "full_name",
            "email",
            "phone",
            "preferred_contact",
            "issue_summary",
        }
        response = user.respond_to_question(
            "Is this landlord/tenant?",
            ["legal_domain"],
        )
        assert response == "yes"

    def test_respond_to_domain_rejection(self):
        """Test rejecting domain."""
        user = DumbUser(confirm_domain=False)
        user.answered_fields = {
            "full_name",
            "email",
            "phone",
            "preferred_contact",
            "issue_summary",
        }
        response = user.respond_to_question(
            "Is this landlord/tenant?",
            ["legal_domain"],
        )
        assert "no" in response.lower()

    def test_respond_to_domain_fields(self):
        """Test responding to domain-specific questions."""
        user = DumbUser()
        response = user.respond_to_question(
            "What state?",
            ["state", "deposit_amount"],
        )
        assert response == "California"

    def test_respond_to_deposit_question(self):
        """Test responding to deposit amount."""
        user = DumbUser()
        user.answered_fields.add("state")
        response = user.respond_to_question(
            "Deposit amount?",
            ["deposit_amount"],
        )
        assert "$2,000" in response or "2000" in response

    def test_turn_count(self):
        """Test turn counter increments."""
        user = DumbUser()
        assert user.turn_count == 0
        user.respond_to_question("Name?", ["full_name"])
        assert user.turn_count == 1
        user.respond_to_question("Email?", ["email"])
        assert user.turn_count == 2

    def test_reset(self):
        """Test reset clears state."""
        user = DumbUser()
        user.respond_to_question("Name?", ["full_name"])
        assert user.turn_count == 1
        user.reset()
        assert user.turn_count == 0
        assert len(user.answered_fields) == 0

    def test_empty_missing_fields_returns_confirmation(self):
        """Test empty missing fields returns confirmation."""
        user = DumbUser()
        response = user.respond_to_question("Is this correct?", [])
        assert "correct" in response.lower() or "yes" in response.lower()


class TestScriptedUser:
    """Tests for ScriptedUser."""

    def test_script_playback(self):
        """Test script plays back in order."""
        user = ScriptedUser(["Hello", "My name is John", "Goodbye"])
        assert user.get_next_message() == "Hello"
        assert user.get_next_message() == "My name is John"
        assert user.get_next_message() == "Goodbye"

    def test_script_exhausted(self):
        """Test script returns empty when exhausted."""
        user = ScriptedUser(["One message"])
        user.get_next_message()
        assert user.get_next_message() == ""

    def test_has_more_messages(self):
        """Test has_more_messages check."""
        user = ScriptedUser(["A", "B"])
        assert user.has_more_messages() is True
        user.get_next_message()
        assert user.has_more_messages() is True
        user.get_next_message()
        assert user.has_more_messages() is False

    def test_reset_script(self):
        """Test reset restarts script."""
        user = ScriptedUser(["A", "B"])
        user.get_next_message()
        user.get_next_message()
        user.reset()
        assert user.get_next_message() == "A"


class TestUserProfile:
    """Tests for UserProfile."""

    def test_default_profile(self):
        """Test default profile creation."""
        profile = UserProfile()
        assert profile.name == "John Smith"
        assert profile.email == "john@example.com"

    def test_custom_profile(self):
        """Test custom profile."""
        profile = UserProfile(
            name="Jane Doe",
            email="jane@test.com",
            issue="family_law",
        )
        assert profile.name == "Jane Doe"
        assert profile.issue == "family_law"

    def test_to_contact_answers(self):
        """Test contact answers extraction."""
        profile = UserProfile(
            name="Test User",
            email="test@test.com",
            phone="123-456-7890",
            preferred_contact="sms",
        )
        answers = profile.to_contact_answers()
        assert answers["full_name"] == "Test User"
        assert answers["email"] == "test@test.com"
        assert answers["phone"] == "123-456-7890"
        assert answers["preferred_contact"] == "sms"

    def test_to_domain_answers(self):
        """Test domain answers extraction."""
        profile = UserProfile(
            issue_details={
                "state": "Texas",
                "deposit_amount": 1500,
                "has_photos": True,
            }
        )
        answers = profile.to_domain_answers()
        assert answers["state"] == "Texas"
        assert answers["deposit_amount"] == "1500"
        assert answers["has_photos"] == "yes"

    def test_create_dumb_user(self):
        """Test creating DumbUser from profile."""
        profile = UserProfile(
            name="Test",
            email="test@example.com",
            phone="555-1234",
            preferred_contact="email",
        )
        user = profile.create_dumb_user()
        assert user.contact_answers["full_name"] == "Test"
        assert user.contact_answers["email"] == "test@example.com"

    def test_default_user_constant(self):
        """Test DEFAULT_USER constant."""
        assert DEFAULT_USER.name == "Jane Doe"
        assert DEFAULT_USER.issue == "landlord_tenant"
        assert DEFAULT_USER.issue_details["state"] == "New York"
