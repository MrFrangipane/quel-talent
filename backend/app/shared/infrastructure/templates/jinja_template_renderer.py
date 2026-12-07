from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.shared.domain.services.template_renderer import TemplateRenderer


class JinjaTemplateRenderer(TemplateRenderer):
    def __init__(self, templates_folder: Path):
        self._environment = Environment(
            loader=FileSystemLoader(str(templates_folder)),
            autoescape=select_autoescape(["html", "j2"]),
        )

    def render(self, template_name: str, variables: dict[str, Any]) -> str:
        return self._environment.get_template(template_name).render(**variables)
