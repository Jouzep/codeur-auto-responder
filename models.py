"""Data models for the Codeur.com auto-responder."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class BudgetType(Enum):
    UNDER = "under"          # "Moins de 500 €"
    RANGE = "range"          # "500 € à 1 000 €"
    ABOVE = "above"          # "10 000 € et plus"
    QUOTE_REQUEST = "quote"  # "Demande de devis"


class ProjectStatus(Enum):
    NEW = "new"
    FILTERED_OUT = "filtered_out"
    AI_GENERATED = "ai_generated"
    NOTIFIED = "notified"


@dataclass
class Budget:
    budget_type: BudgetType
    raw_text: str
    min_value: Optional[int] = None
    max_value: Optional[int] = None


@dataclass
class Project:
    id: str
    title: str
    link: str
    pub_date: str
    description: str
    budget: Optional[Budget] = None
    categories: list[str] = field(default_factory=list)
    description_full: Optional[str] = None
    status: ProjectStatus = ProjectStatus.NEW


@dataclass
class GeneratedResponse:
    project_id: str
    ai_paragraph: str
    full_response: str
