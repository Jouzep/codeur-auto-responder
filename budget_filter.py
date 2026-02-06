"""Budget parsing and filtering for Codeur.com project descriptions.

Handles 5 exhaustive budget formats from the RSS feed:
  - "Moins de 500 €"       → BudgetType.UNDER
  - "500 € à 1 000 €"      → BudgetType.RANGE
  - "1 000 € à 10 000 €"   → BudgetType.RANGE
  - "10 000 € et plus"     → BudgetType.ABOVE
  - "Demande de devis"     → BudgetType.QUOTE_REQUEST
"""

import re
from typing import Optional

from config import Config
from models import Budget, BudgetType


def _parse_french_number(text: str) -> int:
    """Parse a French-formatted number (e.g. '1 000', '10\xa0000') to int."""
    # Remove non-breaking spaces (\xa0), regular spaces, and dots used as thousands separators
    cleaned = text.replace("\xa0", "").replace(" ", "").replace(".", "")
    return int(cleaned)


def parse_budget(raw_text: str) -> Optional[Budget]:
    """Parse a budget string from the RSS description into a Budget object.

    Returns None if the format is unrecognized.
    """
    text = raw_text.strip()

    # "Demande de devis"
    if "devis" in text.lower():
        return Budget(budget_type=BudgetType.QUOTE_REQUEST, raw_text=text)

    # "Moins de X €"
    match = re.match(r"Moins de\s+([\d\s\xa0.]+)\s*€", text)
    if match:
        value = _parse_french_number(match.group(1))
        return Budget(budget_type=BudgetType.UNDER, raw_text=text, max_value=value)

    # "X € à Y €"  (range)
    match = re.match(r"([\d\s\xa0.]+)\s*€\s*à\s*([\d\s\xa0.]+)\s*€", text)
    if match:
        min_val = _parse_french_number(match.group(1))
        max_val = _parse_french_number(match.group(2))
        return Budget(budget_type=BudgetType.RANGE, raw_text=text, min_value=min_val, max_value=max_val)

    # "X € et plus"
    match = re.match(r"([\d\s\xa0.]+)\s*€\s*et plus", text)
    if match:
        value = _parse_french_number(match.group(1))
        return Budget(budget_type=BudgetType.ABOVE, raw_text=text, min_value=value)

    return None


def should_accept_project(budget: Optional[Budget], config: Config) -> bool:
    """Determine whether a project should be accepted based on its budget.

    Rules:
      - RANGE: always accept (e.g. "500 € à 1 000 €")
      - ABOVE: always accept (e.g. "10 000 € et plus")
      - UNDER: accept if config.accept_under_500 is True, otherwise check max_value >= min_budget
      - QUOTE_REQUEST: accept if config.accept_quote_request is True
      - None (unparseable): accept by default (don't miss opportunities)
    """
    if budget is None:
        return True

    if budget.budget_type == BudgetType.RANGE:
        return True

    if budget.budget_type == BudgetType.ABOVE:
        return True

    if budget.budget_type == BudgetType.UNDER:
        if config.accept_under_500:
            return True
        # If not accepting all under-500, check against min_budget
        return (budget.max_value or 0) >= config.min_budget

    if budget.budget_type == BudgetType.QUOTE_REQUEST:
        return config.accept_quote_request

    return True
