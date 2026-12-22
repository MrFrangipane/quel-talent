import pytest

from app.config import settings
from app.mailing.dependencies import get_mailing_adapters


async def test_dry_run_needs_no_api_key_and_adds_no_contact(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "brevo_api_key", "")
    subscribers, _ = get_mailing_adapters(dry_run=True, dry_run_folder=tmp_path)
    assert await subscribers.subscribe("ada@example.org") is True  # would fail if it reached Brevo
    with pytest.raises(SystemExit):  # listing the real subscribers does need the key
        await subscribers.list_subscribers()


def test_sending_needs_the_api_key(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "brevo_api_key", "")
    with pytest.raises(SystemExit):
        get_mailing_adapters(dry_run=False, dry_run_folder=tmp_path)
