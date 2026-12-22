from pathlib import PurePath

from app.shared.domain.errors import BusinessRuleViolation

ALLOWED_EXTENSIONS = (".png", ".jpg", ".jpeg", ".pdf")


def check_upload(filename: str, content: bytes, max_size: int) -> None:
    """Raise when a file cannot be a proof."""
    if PurePath(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise BusinessRuleViolation("Type de fichier invalide (png, jpg ou pdf uniquement)")
    if not content:
        raise BusinessRuleViolation("Le fichier est vide")
    if len(content) > max_size:
        raise BusinessRuleViolation(f"Fichier trop volumineux (maximum {max_size // (1024 * 1024)} Mo)")
