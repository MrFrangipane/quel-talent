from abc import ABC, abstractmethod
from typing import Any


class TemplateRenderer(ABC):
    """Port rendering a named text/HTML template with variables."""

    @abstractmethod
    def render(self, template_name: str, variables: dict[str, Any]) -> str:
        """Render the template called `template_name`."""
