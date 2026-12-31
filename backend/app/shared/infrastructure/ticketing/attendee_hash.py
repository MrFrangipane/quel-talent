import hashlib


def attendee_hash(first_name: str, last_name: str, payer_email: str) -> str:
    """Stable attendee id, identical to the legacy application's so stored rows keep matching."""
    key = f"{first_name.capitalize()} {last_name.capitalize()}-{payer_email.lower()}"
    return hashlib.sha256(key.encode()).hexdigest()
