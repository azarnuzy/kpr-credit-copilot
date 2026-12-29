"""Runtime configuration: LLM and business limits."""

from dataclasses import dataclass, field
from typing import Any

from .config import Limits


@dataclass
class Context:
    llm: Any = None
    limits: Limits = field(default_factory=Limits)