from dataclasses import replace

from app.content.domain.models.content import ContentScope
from app.mailing.application.dto.mailing_dto import (
    MailContentPreviewRequest,
    MailPreviewRecipientResponse,
    MailPreviewRequest,
    MailPreviewResponse,
    to_missing_response,
)
from app.mailing.domain.models.content_sheet import ContentSheet
from app.mailing.domain.models.recipient import (
    RecipientContext,
    RecipientTeam,
    allowed_variable_names,
    example_recipient,
)
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_renderer import MailRenderer, MailRenderingError
from app.mailing.domain.services.unsubscribe_links import EXAMPLE_TOKEN, UnsubscribeLinks
from app.shared.domain.errors import BusinessRuleViolation, NotFound


class PreviewMailTemplateQuery:
    """Renders a template being edited (saved or not) for one contact of an edition. Template problems are
    returned, not raised, so the editor can show them while the user types."""

    def __init__(self, audience: MailAudience, renderer: MailRenderer, links: UnsubscribeLinks):
        self._audience = audience
        self._renderer = renderer
        self._links = links

    async def execute(self, body: MailPreviewRequest) -> MailPreviewResponse:
        audience = await self._audience.load(body.edition_id)
        if audience is None:
            raise NotFound("Edition not found")
        if body.contact_key is not None:
            recipient = audience.find(body.contact_key)
            if recipient is None:
                raise BusinessRuleViolation("Cette personne n'est ni invitée ni inscrite à cette édition")
        else:
            recipient = audience.recipients[0] if audience.recipients else None

        shown = (
            MailPreviewRecipientResponse(
                contact_key=recipient.contact_key, full_name=recipient.full_name, email=recipient.email
            )
            if recipient
            else None
        )
        return _render(
            self._renderer,
            self._links,
            body.subject,
            body.body_mjml,
            recipient or example_recipient(audience.edition),
            shown,
        )


class PreviewContentQuery:
    """The sheet of a team or of the edition, as it is being filled in, in the template chosen for it (or a
    simple one of the app). For an example person: whoever fills it in may not see the contacts."""

    def __init__(
        self,
        audience: MailAudience,
        templates: MailTemplateRepository,
        renderer: MailRenderer,
        links: UnsubscribeLinks,
        default_template: str,
    ):
        self._audience = audience
        self._templates = templates
        self._renderer = renderer
        self._links = links
        self._default_template = default_template

    async def execute(self, body: MailContentPreviewRequest) -> MailPreviewResponse:
        edition = await self._audience.load_edition(body.edition_id)
        if edition is None:
            raise NotFound("Edition not found")
        draft = body.content
        sheet = {
            "name": draft.name,
            "color": draft.color,
            "secondary_color": draft.secondary_color,
            "background_color": draft.background_color,
            "text_color": draft.text_color,
            "banner": draft.banner_url,
            "logo": draft.logo_url,
            "description": draft.description.strip(),
            "field_values": {key: value.strip() for key, value in draft.field_values.items()},
        }
        if body.scope is ContentScope.EDITION:
            edition = replace(edition, content=ContentSheet(**sheet))
            recipient = replace(example_recipient(edition), team=None)
            name = edition.edition_sheet.name
        else:
            team = RecipientTeam(**sheet, fields=edition.team_fields, id=body.team_id or 0)
            others = tuple(team if t.id == body.team_id else t for t in edition.teams)
            edition = replace(edition, teams=others)
            recipient = replace(example_recipient(edition), team=team)
            name = team.name
        template = await self._templates.find_template_by_preview_scope(body.scope)
        return _render(
            self._renderer,
            self._links,
            template.subject if template else name,
            template.body_mjml if template else self._default_template,
            recipient,
            None,
        )


def _render(
    renderer: MailRenderer,
    links: UnsubscribeLinks,
    subject: str,
    body_mjml: str,
    recipient: RecipientContext,
    shown: MailPreviewRecipientResponse | None,
) -> MailPreviewResponse:
    edition = recipient.edition
    errors = renderer.check(subject, body_mjml, allowed_variable_names(edition.fields, edition.media))
    if not errors:
        try:
            mail = renderer.render(
                subject,
                body_mjml,
                recipient.variables(),
                links.page_url(EXAMPLE_TOKEN),
                edition.style,
            )
            return MailPreviewResponse(
                subject=mail.subject,
                html=mail.html,
                text=mail.text,
                errors=[],
                recipient=shown,
                missing=[to_missing_response(value, 1) for value in mail.missing],
            )
        except MailRenderingError as error:
            errors = [error.message]
    return MailPreviewResponse(subject="", html="", text="", errors=errors, recipient=shown, missing=[])
