from dataclasses import dataclass, field

from app.mailing.domain.models.mail_template import MailTemplate
from app.mailing.domain.models.recipient import RecipientContext
from app.mailing.domain.models.recipient_filter import RecipientFilter
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_renderer import MailRenderer, MailRenderingError, RenderedMail


@dataclass(frozen=True)
class RenderingFailure:
    recipient: RecipientContext
    error: str


@dataclass
class CampaignPlan:
    """A template rendered for every selected attendee: what the summary shows and what creation saves."""

    template: MailTemplate
    rendered: list[tuple[RecipientContext, RenderedMail]] = field(default_factory=list)
    failures: list[RenderingFailure] = field(default_factory=list)

    @property
    def recipients(self) -> list[RecipientContext]:
        return [r for r, _ in self.rendered] + [f.recipient for f in self.failures]


async def plan_campaign(
    audience: MailAudience,
    templates: MailTemplateRepository,
    renderer: MailRenderer,
    template_id: int,
    recipient_filter: RecipientFilter,
) -> CampaignPlan | None:
    """None when the template or the occurrence does not exist."""
    template = await templates.find_template_by_id(template_id)
    if template is None:
        return None
    loaded = await audience.load(recipient_filter.occurrence_id)
    if loaded is None:
        return None
    plan = CampaignPlan(template=template)
    for recipient in recipient_filter.select(loaded.recipients):
        try:
            mail = renderer.render(template.subject, template.body_html, recipient.variables())
            plan.rendered.append((recipient, mail))
        except MailRenderingError as error:
            plan.failures.append(RenderingFailure(recipient, error.message))
    return plan
