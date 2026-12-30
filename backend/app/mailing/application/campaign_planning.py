from collections import Counter
from dataclasses import dataclass, field

from app.mailing.domain.models.content_sheet import MissingValue
from app.mailing.domain.models.mail_template import MailTemplate
from app.mailing.domain.models.recipient import RecipientContext, allowed_variable_names, attendee_contact_key
from app.mailing.domain.models.recipient_filter import RecipientFilter
from app.mailing.domain.repositories.campaign_repository import MailCampaignRepository
from app.mailing.domain.repositories.suppression_repository import MailSuppressionRepository
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_renderer import MailRenderer, MailRenderingError, RenderedMail
from app.mailing.domain.services.unsubscribe_links import UnsubscribeLinks, new_unsubscribe_token
from app.shared.domain.errors import NotFound


@dataclass(frozen=True)
class RenderingFailure:
    recipient: RecipientContext
    error: str


@dataclass(frozen=True)
class PlannedMail:
    recipient: RecipientContext
    mail: RenderedMail
    unsubscribe_token: str


@dataclass
class CampaignPlan:
    """A template rendered for every selected contact: what the summary shows and what creation saves.
    Contacts who said they cannot come, then who already received one of the filter's series, then
    unsubscribed emails, are left out and counted."""

    template: MailTemplate
    rendered: list[PlannedMail] = field(default_factory=list)
    failures: list[RenderingFailure] = field(default_factory=list)
    excluded_already_received: int = 0
    excluded_unsubscribed: int = 0
    excluded_declined: int = 0

    @property
    def recipients(self) -> list[RecipientContext]:
        return [p.recipient for p in self.rendered] + [f.recipient for f in self.failures]

    def missing(self) -> list[tuple[MissingValue, int]]:
        """What the emails write that nobody filled in, and for how many people. Most people first."""
        return Counter(value for planned in self.rendered for value in planned.mail.missing).most_common()


class CampaignPlanner:
    def __init__(
        self,
        audience: MailAudience,
        templates: MailTemplateRepository,
        renderer: MailRenderer,
        campaigns: MailCampaignRepository,
        suppressions: MailSuppressionRepository,
        links: UnsubscribeLinks,
    ):
        self._audience = audience
        self._templates = templates
        self._renderer = renderer
        self._campaigns = campaigns
        self._suppressions = suppressions
        self._links = links

    async def plan(self, template_id: int, recipient_filter: RecipientFilter) -> CampaignPlan:
        template = await self._templates.find_template_by_id(template_id)
        if template is None:
            raise NotFound("Template not found")
        loaded = await self._audience.load(recipient_filter.edition_id)
        if loaded is None:
            raise NotFound("Edition not found")
        plan = CampaignPlan(template=template)

        matching = recipient_filter.select(loaded.recipients)
        selected = [r for r in matching if not r.is_declined]
        plan.excluded_declined = len(matching) - len(selected)
        received = await self._campaigns.received_contact_keys(set(recipient_filter.not_received_series))
        not_received = [r for r in selected if not _received(r, received)]
        plan.excluded_already_received = len(selected) - len(not_received)
        suppressed = await self._suppressions.find_suppressed({r.email for r in not_received})
        recipients = [r for r in not_received if r.email not in suppressed]
        plan.excluded_unsubscribed = len(not_received) - len(recipients)

        # A field this edition does not have, or a deleted file: nobody can get the email.
        problems = self._renderer.check(
            template.subject,
            template.body_mjml,
            allowed_variable_names(loaded.edition.fields, loaded.edition.media),
        )
        if problems:
            plan.failures = [RenderingFailure(recipient, "\n".join(problems)) for recipient in recipients]
            return plan
        for recipient in recipients:
            token = new_unsubscribe_token()
            try:
                mail = self._renderer.render(
                    template.subject,
                    template.body_mjml,
                    recipient.variables(),
                    self._links.page_url(token),
                    loaded.edition.style,
                )
                plan.rendered.append(PlannedMail(recipient, mail, token))
            except MailRenderingError as error:
                plan.failures.append(RenderingFailure(recipient, error.message))
        return plan


def _received(recipient: RecipientContext, received: set[str]) -> bool:
    """By contact key, or by ticket: a holder emailed before being added to the invite list counts."""
    if recipient.contact_key in received:
        return True
    return recipient.attendee_id is not None and attendee_contact_key(recipient.attendee_id) in received
