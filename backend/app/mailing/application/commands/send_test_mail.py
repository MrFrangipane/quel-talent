from app.mailing.application.dto.mailing_dto import SendTestMailRequest, SendTestMailResponse
from app.mailing.domain.models.recipient import example_recipient
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_audience import MailAudience
from app.mailing.domain.services.mail_renderer import MailRenderer
from app.mailing.domain.services.mail_sender import MailIdentity, MailSender, MailSendingError, OutgoingMail
from app.mailing.domain.services.unsubscribe_links import EXAMPLE_TOKEN, UnsubscribeLinks
from app.shared.domain.errors import BusinessRuleViolation, EmailDeliveryFailed, NotFound


class SendTestMailCommand:
    """Sends a saved template, written for one contact, to the admin's own address only."""

    def __init__(
        self,
        audience: MailAudience,
        templates: MailTemplateRepository,
        renderer: MailRenderer,
        sender: MailSender,
        identity: MailIdentity,
        links: UnsubscribeLinks,
    ):
        self._audience = audience
        self._templates = templates
        self._renderer = renderer
        self._sender = sender
        self._identity = identity
        self._links = links

    async def execute(self, body: SendTestMailRequest, admin_email: str) -> SendTestMailResponse:
        template = await self._templates.find_template_by_id(body.template_id)
        loaded = await self._audience.load(body.edition_id)
        if template is None:
            raise NotFound("Template not found")
        if loaded is None:
            raise NotFound("Edition not found")
        if body.contact_key is not None:
            recipient = loaded.find(body.contact_key)
            if recipient is None:
                raise BusinessRuleViolation("Cette personne n'est ni invitée ni inscrite à cette édition")
        else:
            recipient = loaded.recipients[0] if loaded.recipients else example_recipient(loaded.edition)

        mail = self._renderer.render(
            template.subject,
            template.body_mjml,
            recipient.variables(),
            self._links.page_url(EXAMPLE_TOKEN),
            recipient.edition.style,
        )
        subject = f"[TEST] {mail.subject}"
        try:
            await self._sender.send(
                OutgoingMail(
                    from_email=self._identity.email,
                    from_name=self._identity.name,
                    to=admin_email,
                    subject=subject,
                    html=mail.html,
                    text=mail.text,
                )
            )
        except MailSendingError as error:
            raise EmailDeliveryFailed(f"L'email de test n'a pas pu être envoyé : {error}") from error
        return SendTestMailResponse(sent_to=admin_email, subject=subject)
