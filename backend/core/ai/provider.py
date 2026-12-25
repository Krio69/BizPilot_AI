"""Provider-neutral interface for text generation."""
from dataclasses import dataclass


@dataclass
class AIResult:
    text: str
    model: str
    prompt_tokens: int = 0
    output_tokens: int = 0
    truncated: bool = False


class AIError(Exception):
    """`message` is safe to show to users; never include keys or raw provider bodies."""

    def __init__(self, code, message, http_status=502):
        super().__init__(message)
        self.code, self.message, self.http_status = code, message, http_status


class AIProvider:
    model = ""

    def is_configured(self):
        raise NotImplementedError

    def generate(self, system, messages):
        """messages: [{"role": "user"|"assistant", "content": str}] oldest first."""
        raise NotImplementedError
