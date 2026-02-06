"""Tests for AI response generation."""

from unittest.mock import patch, MagicMock

import pytest

from ai_responder import (
    _build_user_prompt,
    assemble_full_response,
    generate_ai_paragraph,
)
from profile import SYSTEM_PROMPT, RESPONSE_TEMPLATE, FREELANCER_NAME
from models import Budget, BudgetType, Project


class TestBuildUserPrompt:
    def test_prompt_contains_project_data(self, sample_project):
        prompt = _build_user_prompt(sample_project)

        assert sample_project.title in prompt
        assert "1 000 € à 10 000 €" in prompt
        assert sample_project.description in prompt
        assert "SaaS" in prompt

    def test_prompt_with_no_budget(self):
        project = Project(id="1", title="Test", link="http://test", pub_date="", description="Desc")
        prompt = _build_user_prompt(project)
        assert "Non spécifié" in prompt

    def test_prompt_with_full_description(self, sample_project):
        sample_project.description_full = "Extended description with more details"
        prompt = _build_user_prompt(sample_project)
        assert "Extended description" in prompt


class TestGenerateAiParagraph:
    def test_openai_called_correctly(self, sample_project):
        mock_choice = MagicMock()
        mock_choice.message.content = "Generated paragraph text."

        mock_completion = MagicMock()
        mock_completion.choices = [mock_choice]

        with patch("ai_responder.OpenAI") as mock_openai_cls:
            mock_client = MagicMock()
            mock_client.chat.completions.create.return_value = mock_completion
            mock_openai_cls.return_value = mock_client

            result = generate_ai_paragraph(sample_project, "sk-test")

            assert result == "Generated paragraph text."
            mock_openai_cls.assert_called_once_with(api_key="sk-test")

            call_kwargs = mock_client.chat.completions.create.call_args[1]
            assert call_kwargs["model"] == "gpt-4o-mini"
            assert call_kwargs["temperature"] == 0.7
            assert call_kwargs["max_tokens"] == 100
            assert len(call_kwargs["messages"]) == 2
            assert call_kwargs["messages"][0]["role"] == "system"
            assert call_kwargs["messages"][1]["role"] == "user"


class TestAssembleFullResponse:
    def test_response_structure(self):
        response = assemble_full_response("123", "AI generated paragraph here.")

        assert response.project_id == "123"
        assert response.ai_paragraph == "AI generated paragraph here."
        assert "Bonjour," in response.full_response
        assert "AI generated paragraph here." in response.full_response
        assert FREELANCER_NAME in response.full_response

    def test_accompaniment_in_response(self):
        response = assemble_full_response("123", "Test paragraph.")

        assert "accompagnement" in response.full_response
        assert "Disponible immédiatement" in response.full_response

    def test_response_under_1000_chars(self):
        long_ai = "A" * 600
        response = assemble_full_response("123", long_ai)
        assert len(response.full_response) <= 1000


class TestSystemPrompt:
    def test_prompt_contains_instructions(self):
        assert "INSTRUCTIONS" in SYSTEM_PROMPT
        assert "caractères" in SYSTEM_PROMPT

    def test_prompt_contains_matching_rules(self):
        assert "pertinent" in SYSTEM_PROMPT
