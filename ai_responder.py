"""AI-powered response generator using OpenAI GPT-4o-mini.

Generates personalized response paragraphs that cite relevant portfolio
projects based on the project's domain.
"""

import logging

from openai import OpenAI

from models import GeneratedResponse, Project
from profile import SYSTEM_PROMPT, RESPONSE_TEMPLATE

logger = logging.getLogger(__name__)


def _build_user_prompt(project: Project) -> str:
    """Build the user message with project context for the AI."""
    description = project.description_full or project.description
    budget_text = project.budget.raw_text if project.budget else "Non spécifié"
    categories = ", ".join(project.categories) if project.categories else "Non spécifiées"

    return f"""=== PROJET CLIENT ===
Titre: {project.title}
Budget: {budget_text}
Description: {description}
Catégories: {categories}"""


def generate_ai_paragraph(project: Project, api_key: str) -> str:
    """Generate a personalized paragraph using GPT-4o-mini.

    Returns the raw AI-generated paragraph text.
    """
    client = OpenAI(api_key=api_key)

    user_prompt = _build_user_prompt(project)
    logger.info("Generating AI response for project %s: %s", project.id, project.title)

    completion = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.7,
        max_tokens=100,
    )

    paragraph = completion.choices[0].message.content.strip()
    logger.info("AI paragraph generated (%d chars)", len(paragraph))
    return paragraph


MAX_RESPONSE_LENGTH = 1000


def assemble_full_response(project_id: str, ai_paragraph: str) -> GeneratedResponse:
    """Assemble the complete response from template + AI paragraph.

    Ensures the total response stays under 1000 characters.
    """
    full_response = RESPONSE_TEMPLATE.format(ai_paragraph=ai_paragraph)

    # Safety: truncate AI paragraph if total exceeds limit
    if len(full_response) > MAX_RESPONSE_LENGTH:
        overhead = len(RESPONSE_TEMPLATE.format(ai_paragraph=""))
        max_ai_len = MAX_RESPONSE_LENGTH - overhead
        ai_paragraph = ai_paragraph[:max_ai_len]
        full_response = RESPONSE_TEMPLATE.format(ai_paragraph=ai_paragraph)

    return GeneratedResponse(
        project_id=project_id,
        ai_paragraph=ai_paragraph,
        full_response=full_response,
    )
