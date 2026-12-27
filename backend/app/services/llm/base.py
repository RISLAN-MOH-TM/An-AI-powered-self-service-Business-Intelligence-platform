from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class LLMGenerationResult:
    raw_text: str
    provider: str
    model: str
    sql: Optional[str] = None
    explanation: str = ""
    clarification_needed: Optional[str] = None
    tokens_used: Optional[int] = None


class LLMProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    def generate(self, prompt: str, model: Optional[str] = None) -> LLMGenerationResult:
        """Send prompt to the language model and return raw text response. Must NEVER execute SQL."""
