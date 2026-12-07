"""Send a mailing campaign through Brevo.

Examples (from backend/):
  uv run send-mailing "Trailer" --from-email contact@example.org --from-name "Asso" --recipients-csv a.csv
  uv run send-mailing "Equipes" ... --recipients-csv equipes.csv --group-variables teams.json
  uv run send-mailing "Questionnaire" ... --recipients-csv participants.csv --helloasso-order-ids slug-a

Recipients CSV: first column = email; with --group-variables the second column is a group key whose
variables are read from the JSON file ({"<group>": {"var": "value"}}). --helloasso-order-ids adds an
`order_id` variable per recipient. Without --send, emails are only written to ./mailing-dry-run/.
"""

import argparse
import asyncio
import csv
import json
import logging
from pathlib import Path
from typing import Any

from app.config import settings
from app.mailing.application.commands.send_mailing import SendMailingCommand
from app.mailing.dependencies import get_mailing_adapters
from app.mailing.domain.models.mailing import EmailAuthor
from app.mailing.infrastructure.files.file_mailing_adapters import (
    FolderTemplateSource,
    JinjaStringTemplateEngine,
)
from app.shared.dependencies import get_ticketing_catalog

_logger = logging.getLogger("send-mailing")


def _read_csv(path: Path) -> list[list[str]]:
    with path.open(newline="", encoding="utf-8") as file:
        return [row for row in csv.reader(file) if row and row[0].strip()]


async def _order_ids(slugs: list[str], recipients: list[str]) -> dict[str, dict[str, Any]]:
    catalog = get_ticketing_catalog()
    order_by_email: dict[str, int] = {}
    for slug in slugs:
        for holder in await catalog.list_ticket_holders(slug):
            order_by_email.setdefault(holder.email.lower(), holder.order_id)
    result = {}
    for recipient in recipients:
        if recipient.lower() in order_by_email:
            result[recipient.lower()] = {"order_id": str(order_by_email[recipient.lower()])}
        else:
            _logger.warning("No HelloAsso order found for %s", recipient)
    return result


async def _run(args: argparse.Namespace) -> int:
    recipients: list[str] | None = None
    per_recipient: dict[str, dict[str, Any]] = {}
    if args.recipients_csv:
        rows = _read_csv(Path(args.recipients_csv))
        recipients = [row[0].strip().lower() for row in rows]
        if args.group_variables:
            groups = json.loads(Path(args.group_variables).read_text(encoding="utf-8"))
            per_recipient = {
                row[0].strip().lower(): groups.get(row[1].strip(), {}) for row in rows if len(row) > 1
            }
    if args.helloasso_order_ids:
        if recipients is None:
            raise SystemExit("--helloasso-order-ids requires --recipients-csv")
        for email, variables in (await _order_ids(args.helloasso_order_ids, recipients)).items():
            per_recipient.setdefault(email, {}).update(variables)
        recipients = [r for r in recipients if "order_id" in per_recipient.get(r, {})]

    subscribers, sender = get_mailing_adapters(dry_run=not args.send, dry_run_folder=Path("mailing-dry-run"))
    report = await SendMailingCommand(
        subscribers, FolderTemplateSource(Path(args.templates)), JinjaStringTemplateEngine(), sender
    ).execute(
        author=EmailAuthor(email=args.from_email, name=args.from_name),
        template_name=args.template,
        recipients=recipients,
        variables=dict(v.split("=", 1) for v in args.var),
        per_recipient_variables=per_recipient,
        subscribe_recipients=args.subscribe,
    )
    _logger.info("%s: %s sent, %s failed", report.template_name, report.sent_count, report.failed_count)
    return 1 if report.failed_count else 0


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("template", help="template name (files <name>.html and <name>.txt)")
    parser.add_argument("--from-email", required=True)
    parser.add_argument("--from-name", required=True)
    parser.add_argument("--templates", default=str(Path(settings.resources_path) / "mailing-templates"))
    parser.add_argument(
        "--recipients-csv", help="CSV whose first column is the email (default: all subscribers)"
    )
    parser.add_argument("--group-variables", help="JSON of variables per group key (CSV second column)")
    parser.add_argument("--helloasso-order-ids", nargs="+", metavar="SLUG", help="add order_id per recipient")
    parser.add_argument("--var", action="append", default=[], metavar="KEY=VALUE", help="global variable")
    parser.add_argument("--subscribe", action="store_true", help="add recipients to the Brevo contacts first")
    parser.add_argument(
        "--send", action="store_true", help="really send (default: dry run to ./mailing-dry-run)"
    )
    raise SystemExit(asyncio.run(_run(parser.parse_args())))


if __name__ == "__main__":
    main()
