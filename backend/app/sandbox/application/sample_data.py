import random
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from app.content.application.commands.manage_content import (
    EditionContents,
    SaveContentFieldsCommand,
    SaveEditionContentCommand,
)
from app.content.application.dto.content_dto import (
    ContentFieldRequest,
    ContentFieldsRequest,
    EditionContentRequest,
)
from app.content.domain.models.content import ContentScope, FieldType
from app.content.domain.repositories.content_repository import ContentRepository
from app.departments.application.commands.save_department import CreateDepartmentCommand
from app.departments.application.commands.save_department_budget import SaveDepartmentBudgetCommand
from app.departments.application.dto.departments_dto import DepartmentBudgetRequest, DepartmentRequest
from app.departments.domain.repositories.department_repository import (
    DepartmentBudgetRepository,
    DepartmentRepository,
)
from app.events.application.commands.save_edition import CreateEditionCommand, UpdateEditionCommand
from app.events.application.commands.save_event import CreateEventCommand
from app.events.application.dto.events_dto import CreateEditionRequest, EventRequest, UpdateEditionRequest
from app.events.domain.repositories.event_repository import EditionRepository, EventRepository
from app.finance.application.commands.generate_expense_report import GenerateExpenseReportCommand
from app.finance.application.commands.save_reference_data import SaveIncomeTypeCommand
from app.finance.application.commands.submit_proof import SubmitExpenseProofCommand, SubmitIncomeProofCommand
from app.finance.application.commands.update_expense_proof import ReviewExpenseProofCommand
from app.finance.application.dto.finance_dto import ProofSubmission, ReviewExpenseProofRequest, TypeRequest
from app.finance.domain.models.actor import Actor
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository, IncomeProofRepository
from app.finance.domain.repositories.reference_repository import (
    ExpenseTypeRepository,
    IncomeTypeRepository,
    ProofStateRepository,
)
from app.finance.domain.services.document_storage import DocumentStorage
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.identity.domain.models.user import User, fictional_sub
from app.identity.domain.repositories.user_repository import UserRepository
from app.mailing.application.campaign_planning import CampaignPlanner
from app.mailing.application.commands.manage_campaign import CreateMailCampaignCommand
from app.mailing.application.commands.manage_suppressions import AddMailSuppressionCommand
from app.mailing.application.commands.save_style import SaveMailStyleCommand
from app.mailing.application.commands.save_template import CreateMailTemplateCommand
from app.mailing.application.dto.mailing_dto import (
    CreateMailCampaignRequest,
    MailStyleRequest,
    MailSuppressionRequest,
    MailTemplateRequest,
    RecipientFilterDto,
    to_recipient_filter,
)
from app.mailing.domain.models.mail_style import MailFont
from app.mailing.domain.models.recipient_filter import AudienceKind
from app.mailing.domain.repositories.campaign_repository import MailCampaignRepository
from app.mailing.domain.repositories.style_repository import MailStyleRepository
from app.mailing.domain.repositories.suppression_repository import MailSuppressionRepository
from app.mailing.domain.repositories.template_repository import MailTemplateRepository
from app.mailing.domain.services.mail_media import MailMedia
from app.mailing.domain.services.mail_renderer import MailRenderer
from app.media.application.commands.manage_media import UploadMediaCommand
from app.moodboard.application.commands.manage_moodboard import (
    AddMoodboardImageCommand,
    AddMoodboardItemCommand,
)
from app.moodboard.domain.models.moodboard_item import Frame, RectangleContent, TextContent, TextSize
from app.organizations.domain.models.organization import Organization
from app.planning.application.commands.edit_event_templates import SaveEventTemplateCommand
from app.planning.application.commands.edit_missions import AssignCommand, CreateMissionsCommand
from app.planning.application.commands.edit_tasks import (
    CreateTasksCommand,
    SetTaskAssigneeCommand,
    SetTaskDoneCommand,
)
from app.planning.application.commands.save_volunteer import SaveVolunteerCommand
from app.planning.application.dto.event_template_dto import (
    EventTemplateRequest,
    MissionTemplateLineDto,
    TaskTemplateLineDto,
)
from app.planning.application.dto.planning_dto import AssignRequest, MissionPlanRequest, VolunteerRequest
from app.planning.application.dto.task_dto import TaskAssigneeRequest, TaskDoneRequest, TaskRequest
from app.planning.domain.repositories.event_template_repository import EventTemplateRepository
from app.planning.domain.repositories.planning_repository import MissionRepository, VolunteerRepository
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.sandbox.application import sample_story as story
from app.sandbox.domain.services.ports import SamplePapers
from app.shared.domain.models.ticketing import TicketHolder
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.surveys.application.commands.manage_survey import CreateSurveyCommand, SetSurveyFlagCommand
from app.surveys.application.dto.surveys_dto import CreateSurveyRequest, SurveyDefinition
from app.surveys.domain.models.survey import SurveyAnswer
from app.surveys.domain.repositories.survey_repository import SurveyRepository
from app.surveys.domain.services.survey_audience import SurveyAudience
from app.ticketing.application.commands.assign_attendees import (
    AssignRandomTeamsCommand,
    UpdateAttendeesCommand,
)
from app.ticketing.application.commands.manage_invitees import (
    ImportInviteesCommand,
    JoinWaitlistCommand,
    MarkOfferedCommand,
    SetDeclinedCommand,
)
from app.ticketing.application.commands.save_team import CreateTeamCommand
from app.ticketing.application.dto.ticketing_dto import (
    BulkAssignmentRequest,
    InviteeIdsRequest,
    InviteeImportRequest,
    InviteesDeclinedRequest,
    TeamRequest,
)
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.repositories.invitee_repository import InviteeRepository
from app.ticketing.domain.services.edition_directory import EditionDirectory

_TICKET_PRICE = 35
_SEASONS = ("Hiver", "Printemps", "Été", "Automne")


@dataclass(frozen=True)
class SampleDataTools:
    """What the commands of the app need. They all share the session of the request."""

    users: UserRepository
    events: EventRepository
    editions: EditionRepository
    departments: DepartmentRepository
    budgets: DepartmentBudgetRepository
    expense_types: ExpenseTypeRepository
    income_types: IncomeTypeRepository
    states: ProofStateRepository
    expenses: ExpenseProofRepository
    incomes: IncomeProofRepository
    finance_directory: FinanceDirectory
    documents: DocumentStorage
    catalog: TicketingCatalog
    edition_directory: EditionDirectory
    teams: TeamRepository
    attendees: AttendeeAssignmentRepository
    invitees: InviteeRepository
    surveys: SurveyRepository
    survey_audience: SurveyAudience
    volunteers: VolunteerRepository
    missions: MissionRepository
    tasks: TaskRepository
    event_templates: EventTemplateRepository
    planning_directory: PlanningDirectory
    contents: ContentRepository
    mail_templates: MailTemplateRepository
    mail_campaigns: MailCampaignRepository
    mail_suppressions: MailSuppressionRepository
    mail_styles: MailStyleRepository
    mail_renderer: MailRenderer
    mail_media: MailMedia
    mail_planner: CampaignPlanner
    upload_media: UploadMediaCommand
    add_moodboard_image: AddMoodboardImageCommand
    add_moodboard_item: AddMoodboardItemCommand
    papers: SamplePapers
    max_upload_size: int


@dataclass(frozen=True)
class _Edition:
    event_id: int
    id: int
    day: date
    holders: list[TicketHolder]


def _season(day: date) -> str:
    """The two editions are six months apart: never the same season."""
    return f"{_SEASONS[day.month % 12 // 3]} {day.year}"


class SampleData:
    """Fills a new or an emptied sandbox with a bit of everything, in every state, through the commands of the
    app: what users could have done themselves. Dates are counted from today."""

    def __init__(
        self,
        tools: SampleDataTools,
        enter: Callable[[Organization], None],
        report_command: Callable[[Organization], Awaitable[GenerateExpenseReportCommand]],
    ):
        self._tools = tools
        self._enter = enter
        self._report_command = report_command

    async def fill(self, organization: Organization, today: date) -> None:
        self._enter(organization)
        users = await self._members(organization)
        departments = await self._departments()
        past, coming = await self._editions()
        await self._budgets(past, coming, departments, users)
        await self._finances(organization, past, coming, departments, users, today)
        await self._content(coming, users[story.TREASURER].email)
        await self._people(past, coming, users["jeanne"].email)
        await self._surveys(organization, past, coming)
        await self._planning(coming, departments, users, today)
        await self._moodboard(coming)
        await self._mailing(coming, users["jeanne"].email)

    # ── Who and what ──────────────────────────────────────
    async def _members(self, organization: Organization) -> dict[str, User]:
        """Accounts nobody can log in to: no identity provider gives such a subject. Kept by a reset, which
        gives them their roles again."""
        users = {}
        for member in story.MEMBERS:
            sub = fictional_sub(organization.id, member.key)
            user = await self._tools.users.find_user_by_idp_sub(sub) or User(idp_sub=sub, email="")
            user.email = f"{member.key}@example.org"
            user.name, user.surname = member.name, member.surname
            user.roles, user.is_active = set(member.roles), True
            await self._tools.users.save_member(user)
            users[member.key] = user
        return users

    async def _departments(self) -> dict[str, int]:
        create = CreateDepartmentCommand(self._tools.departments)
        return {
            item.key: (await create.execute(DepartmentRequest(name=item.name, emoji=item.emoji))).id
            for item in story.DEPARTMENTS
        }

    async def _editions(self) -> tuple[_Edition, _Edition]:
        tools = self._tools
        name, emoji = story.EVENT
        event = await CreateEventCommand(tools.events).execute(EventRequest(name=name, emoji=emoji))
        editions = []
        for ticketed in sorted(await tools.catalog.list_events(), key=lambda item: item.start_date):
            day = ticketed.start_date.date()
            edition = await CreateEditionCommand(tools.events, tools.editions).execute(
                event.id, CreateEditionRequest(name=_season(day), date=day)
            )
            await UpdateEditionCommand(tools.editions).execute(
                edition.id,
                UpdateEditionRequest(
                    name=edition.name,
                    date=day,
                    helloasso_slugs=[ticketed.slug],
                    attendance_limit=60,
                    ticket_price=_TICKET_PRICE,
                ),
            )
            holders = await tools.catalog.list_ticket_holders(ticketed.slug)
            editions.append(_Edition(event.id, edition.id, day, holders))
        past, coming = editions
        return past, coming

    # ── Money ─────────────────────────────────────────────
    async def _budgets(
        self, past: _Edition, coming: _Edition, departments: dict[str, int], users: dict[str, User]
    ) -> None:
        save = SaveDepartmentBudgetCommand(self._tools.departments, self._tools.budgets)
        for item in story.DEPARTMENTS:
            for edition, budget in ((past, item.past_budget), (coming, item.next_budget)):
                body = DepartmentBudgetRequest(
                    allocated_budget=budget,
                    chief_user_id=users[item.chief].id,
                    deputy_chief_user_id=users[item.deputy].id if item.deputy else None,
                )
                await save.execute(edition.id, departments[item.key], body, can_allocate=True)

    async def _finances(
        self,
        organization: Organization,
        past: _Edition,
        coming: _Edition,
        departments: dict[str, int],
        users: dict[str, User],
        today: date,
    ) -> None:
        tools = self._tools
        await SaveIncomeTypeCommand(tools.income_types).execute(
            None, TypeRequest(name=story.GRANT, emoji="🏛️")
        )
        treasurer = users[story.TREASURER]

        await self._expenses(story.PAST_EXPENSES, past, past.day, departments, users)
        await self._expenses(story.NEXT_EXPENSES, coming, today, departments, users)
        types = {item.name: item.id for item in await tools.income_types.get_all_income_types()}
        submit = SubmitIncomeProofCommand(
            tools.incomes, tools.income_types, tools.documents, tools.finance_directory, tools.max_upload_size
        )
        for item in story.INCOMES:
            edition, day = (past, past.day) if item.is_past else (coming, today)
            form = ProofSubmission(
                event_id=edition.event_id,
                edition_id=edition.id,
                department_id=departments[item.department] if item.department else None,
                type_id=types[item.type],
                amount=item.amount,
                date=day - timedelta(days=item.days),
                description=item.label,
            )
            paper = await tools.papers.invoice(item.payer, form.date, item.label, form.amount)
            await submit.execute(treasurer.id, form, "justificatif.pdf", paper)

        # The past edition is settled: everyone was reimbursed.
        report = await self._report_command(organization)
        reimbursed = {
            item.member: None
            for item in story.PAST_EXPENSES
            if item.state == story.VALIDATED and not item.is_internal
        }
        for member in reimbursed:
            await report.execute(Actor(treasurer.id, is_manager=True), users[member].id, past.id)

    async def _expenses(
        self,
        expenses: list[story.SampleExpense],
        edition: _Edition,
        reference_day: date,
        departments: dict[str, int],
        users: dict[str, User],
    ) -> None:
        tools = self._tools
        types = {item.name: item.id for item in await tools.expense_types.get_all_expense_types()}
        states = {state.name: state.id for state in await tools.states.get_all_states()}
        submit = SubmitExpenseProofCommand(
            tools.expenses,
            tools.expense_types,
            tools.states,
            tools.documents,
            tools.finance_directory,
            tools.max_upload_size,
        )
        review = ReviewExpenseProofCommand(tools.expenses, tools.states)
        reviewer = Actor(users[story.TREASURER].id, is_manager=True)
        for item in expenses:
            form = ProofSubmission(
                event_id=edition.event_id,
                edition_id=edition.id,
                department_id=departments[item.department],
                type_id=types[item.type],
                amount=item.amount,
                date=reference_day - timedelta(days=item.days),
                description=item.label,
                is_internal=item.is_internal,
            )
            paper, filename = tools.papers.receipt, "ticket.jpg"
            if item.is_invoice:
                paper, filename = tools.papers.invoice, "facture.pdf"
            content = await paper(item.shop, form.date, item.label, item.printed_amount)
            proof = await submit.execute(users[item.member].id, form, filename, content)
            if item.state != story.PENDING:
                body = ReviewExpenseProofRequest(state_id=states[item.state], comment=item.comment)
                await review.execute(reviewer, proof.id, body)

    # ── Content, moodboard ────────────────────────────────
    async def _content(self, edition: _Edition, author_email: str) -> None:
        tools = self._tools
        contents = EditionContents(tools.contents, tools.events, tools.editions)
        fields = await SaveContentFieldsCommand(tools.contents, contents).execute(
            edition.id,
            ContentFieldsRequest(
                fields=[
                    ContentFieldRequest(scope=ContentScope.EDITION, label="Lieu", type=FieldType.TEXT),
                    ContentFieldRequest(
                        scope=ContentScope.TEAM, label="Point de rendez-vous", type=FieldType.TEXT
                    ),
                ]
            ),
        )
        place, meeting_point = (field.key for field in fields)
        banner = await tools.upload_media.execute(
            edition.id, "banniere.png", await tools.papers.picture("banniere.png"), author_email
        )
        await tools.upload_media.execute(
            edition.id, "plan-du-site.png", await tools.papers.picture("plan.png"), author_email
        )
        await SaveEditionContentCommand(tools.contents, contents).execute(
            edition.id,
            EditionContentRequest(
                color="#4338ca",
                secondary_color="#fde047",
                banner_url=banner.url,
                description=story.NEXT_DESCRIPTION,
                field_values={place: "Prairie de l'étang, Valbrume"},
            ),
        )
        create_team = CreateTeamCommand(tools.edition_directory, tools.teams, tools.contents)
        for name, color, secondary_color, description, meeting in story.TEAMS:
            await create_team.execute(
                edition.id,
                TeamRequest(
                    name=name,
                    color=color,
                    secondary_color=secondary_color,
                    description=description,
                    field_values={meeting_point: meeting},
                ),
            )

    async def _moodboard(self, edition: _Edition) -> None:
        tools = self._tools

        async def picture(name: str, x: int, y: int, width: int, height: int) -> None:
            content = await tools.papers.picture(name)
            await tools.add_moodboard_image.execute(edition.id, Frame(x, y, width, height), content)

        async def item(content: Any, x: int, y: int, width: int, height: int) -> None:
            await tools.add_moodboard_item.execute(edition.id, Frame(x, y, width, height), content)

        await item(RectangleContent("#e0e7ff"), 0, 0, 1000, 640)
        await item(TextContent("L'ambiance", TextSize.MEDIUM), 40, 30, 400, 60)
        await picture("affiche.png", 40, 110, 360, 480)
        await picture("lampions.png", 430, 110, 530, 300)
        await item(
            TextContent("Des lampions partout, même au-dessus de l'eau", TextSize.SMALL), 430, 430, 530, 60
        )
        await item(RectangleContent("#fef9c3"), 1040, 0, 560, 640)
        await item(TextContent("Couleurs et motifs", TextSize.MEDIUM), 1080, 30, 480, 60)
        for index, color in enumerate(("#1e1b4b", "#4338ca", "#fde047", "#fb923c")):
            await item(RectangleContent(color), 1080 + index * 122, 110, 110, 110)
        await picture("motif.png", 1080, 250, 480, 320)

    # ── Attendees, invitees, surveys ──────────────────────
    async def _people(self, past: _Edition, coming: _Edition, author_email: str) -> None:
        tools = self._tools
        ticketing = (tools.edition_directory, tools.catalog, tools.attendees)
        for edition, staff_count in ((past, 6), (coming, 4)):
            await UpdateAttendeesCommand(*ticketing, tools.teams).execute(
                edition.id,
                BulkAssignmentRequest(
                    attendee_ids=[holder.id for holder in edition.holders[:staff_count]], is_staff=True
                ),
            )
        await AssignRandomTeamsCommand(*ticketing, tools.teams, random.Random(1)).execute(coming.id)

        # Most of those who have a ticket were invited; others have not bought one yet.
        import_invitees = ImportInviteesCommand(tools.edition_directory, tools.invitees)
        buyers = {holder.email: holder for holder in reversed(coming.holders)}
        regulars = [f"{h.email};{h.name};{h.surname}" for h in list(buyers.values())[4:]]
        newcomers = [
            f"invite{number:02}@example.org;{name};{surname}"
            for number, (name, surname) in enumerate(story.NEW_INVITEES, start=1)
        ]
        for lines, group in ((regulars, "Habitués"), (newcomers, "Nouveaux")):
            body = InviteeImportRequest(text="\n".join(lines), group=group)
            await import_invitees.execute(coming.id, body, author_email)
        waiting = [i.id for i in await tools.invitees.get_invitees(coming.id) if i.group == "Nouveaux"]
        invitees = (*ticketing, tools.invitees)
        await JoinWaitlistCommand(*invitees).execute(coming.id, InviteeIdsRequest(invitee_ids=waiting[:5]))
        await MarkOfferedCommand(*invitees).execute(coming.id, InviteeIdsRequest(invitee_ids=waiting[:1]))
        await SetDeclinedCommand(*invitees).execute(
            coming.id, InviteesDeclinedRequest(invitee_ids=waiting[-2:], declined=True)
        )

    async def _surveys(self, organization: Organization, past: _Edition, coming: _Edition) -> None:
        tools = self._tools
        # Their addresses are unique among all the organizations.
        for edition, slug, title, definition, answers in (
            (past, "avis", "Votre avis sur le festival", story.PAST_SURVEY, story.PAST_ANSWERS),
            (coming, "repas-et-envies", "Repas et envies", story.NEXT_SURVEY, story.NEXT_ANSWERS),
        ):
            # Nobody has a ticket there: the order of someone who answered, or for the open one, who did not.
            order_id = edition.holders[0 if edition is past else -1].order_id
            hint = f"Dans ce bac à sable, essayez avec le numéro de commande {order_id}."
            definition = {**definition, "description": f"{definition['description']}\n{hint}"}
            created = await CreateSurveyCommand(tools.surveys, tools.survey_audience).execute(
                CreateSurveyRequest(
                    slug=f"{organization.slug}-{slug}",
                    title=title,
                    edition_id=edition.id,
                    definition=SurveyDefinition.model_validate(definition),
                )
            )
            survey = await tools.surveys.find_survey_by_slug(created.slug)
            for index, holder in enumerate(edition.holders[: len(edition.holders) // 2]):
                await tools.surveys.save_answer(
                    SurveyAnswer(survey.id, holder.id, dict(answers[index % len(answers)]))
                )
            if edition is past:
                await SetSurveyFlagCommand(tools.surveys).execute(created.slug, answers_locked=True)

    # ── Planning ──────────────────────────────────────────
    async def _planning(
        self, edition: _Edition, departments: dict[str, int], users: dict[str, User], today: date
    ) -> None:
        tools = self._tools
        user_id = users["noe"].id
        save_volunteer = SaveVolunteerCommand(tools.volunteers, tools.planning_directory)
        volunteers: dict[str, int] = {}
        for member in story.MEMBERS:
            body = VolunteerRequest(name=member.name, emoji=member.emoji, user_id=users[member.key].id)
            volunteers[member.key] = (await save_volunteer.execute(None, body)).id
        for name, emoji in story.OTHER_VOLUNTEERS:
            volunteers[name] = (
                await save_volunteer.execute(None, VolunteerRequest(name=name, emoji=emoji))
            ).id

        await self._tasks(edition, departments, volunteers, user_id, today)
        await self._missions(edition, departments, volunteers, user_id)
        await SaveEventTemplateCommand(tools.event_templates, tools.planning_directory).execute(
            EventTemplateRequest(
                name="Une édition type",
                tasks=[
                    TaskTemplateLineDto(
                        title="Réserver le terrain", department_id=departments["logistique"], days_before=120
                    ),
                    TaskTemplateLineDto(
                        title="Ouvrir la billetterie", department_id=departments["accueil"], days_before=90
                    ),
                    TaskTemplateLineDto(
                        title="Commander les boissons", department_id=departments["bar"], days_before=30
                    ),
                    TaskTemplateLineDto(title="Faire les comptes", days_before=-14),
                ],
                missions=[
                    MissionTemplateLineDto(
                        title=item.title,
                        department_id=departments[item.department],
                        days_before=-item.days,
                        start=item.start,
                        end=item.end,
                        every_minutes=item.every_minutes,
                        place=item.place,
                        people_needed=item.people_needed,
                    )
                    for item in story.MISSIONS
                ],
            )
        )

    async def _tasks(
        self,
        edition: _Edition,
        departments: dict[str, int],
        volunteers: dict[str, int],
        user_id: uuid.UUID,
        today: date,
    ) -> None:
        tools = self._tools
        asker = (tools.planning_directory, user_id, True)
        created = await CreateTasksCommand(tools.tasks, *asker).execute(
            edition.id,
            [
                TaskRequest(
                    title=item.title,
                    department_id=departments[item.department] if item.department else None,
                    due=today + timedelta(days=item.days) if item.days is not None else None,
                    note=item.note,
                )
                for item in story.TASKS
            ],
        )
        ids = {task.title: task.id for task in created}
        for item in story.TASKS:
            if item.assignee:
                body = TaskAssigneeRequest(assignee=AssignRequest(volunteer_id=volunteers[item.assignee]))
                await SetTaskAssigneeCommand(tools.tasks, tools.volunteers, *asker).execute(
                    ids[item.title], body
                )
            if item.is_done:
                await SetTaskDoneCommand(tools.tasks, *asker).execute(
                    ids[item.title], TaskDoneRequest(is_done=True)
                )

    async def _missions(
        self, edition: _Edition, departments: dict[str, int], volunteers: dict[str, int], user_id: uuid.UUID
    ) -> None:
        tools = self._tools
        asker = (tools.planning_directory, user_id, True)
        for item in story.MISSIONS:
            shifts = await CreateMissionsCommand(tools.missions, *asker).execute(
                edition.id,
                [
                    MissionPlanRequest(
                        title=item.title,
                        department_id=departments[item.department],
                        day=edition.day + timedelta(days=item.days),
                        start=item.start,
                        end=item.end,
                        place=item.place,
                        people_needed=item.people_needed,
                        every_minutes=item.every_minutes,
                    )
                ],
            )
            # One person per shift, and everyone on the mission when there is only one.
            assign = AssignCommand(tools.missions, tools.volunteers, *asker)
            for index, person in enumerate(item.people):
                body = AssignRequest(volunteer_id=volunteers[person])
                await assign.execute(shifts[index % len(shifts)].id, body)

    # ── Emails ────────────────────────────────────────────
    async def _mailing(self, edition: _Edition, author_email: str) -> None:
        tools = self._tools
        await SaveMailStyleCommand(tools.mail_styles).execute(
            MailStyleRequest(
                font=MailFont.TREBUCHET,
                text_size=16,
                color="#4338ca",
                background_color="#ffffff",
                text_color="#1e1b4b",
            )
        )
        create = CreateMailTemplateCommand(
            tools.mail_templates, tools.mail_renderer, tools.contents, tools.mail_media
        )
        await create.execute(
            MailTemplateRequest(
                name="Invitation",
                subject="{{ edition.name }} : on vous garde une place ?",
                body_mjml=story.INVITATION_MAIL,
            ),
            author_email,
        )
        information = await create.execute(
            MailTemplateRequest(
                name="Infos pratiques",
                subject="{{ edition.name }} : tout savoir",
                body_mjml=story.INFORMATION_MAIL,
            ),
            author_email,
        )
        await AddMailSuppressionCommand(tools.mail_suppressions).execute(
            MailSuppressionRequest(email="desinscrit@example.org")
        )
        # Sent by the background sender like any other, which only logs the emails of a sandbox.
        recipients = RecipientFilterDto(edition_id=edition.id, audience=AudienceKind.TICKET_HOLDERS)
        plan = await tools.mail_planner.plan(information.id, to_recipient_filter(recipients))
        await CreateMailCampaignCommand(tools.mail_campaigns, tools.mail_planner).execute(
            CreateMailCampaignRequest(
                recipient_filter=recipients,
                template_id=information.id,
                expected_recipient_count=len(plan.rendered),
                client_request_id=str(uuid.uuid4()),
            ),
            author_email,
        )
