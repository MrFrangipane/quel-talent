from collections.abc import Iterable
from enum import StrEnum

from app.identity.domain.models.role import Role


class Permission(StrEnum):
    """What a user may do in an organization. Routes and pages check permissions, never roles: what each
    role may do is decided in `ROLE_PERMISSIONS` alone."""

    # Expenses and incomes
    SUBMIT_EXPENSES = "submit_expenses"
    ACCESS_OWN_EXPENSES = "access_own_expenses"  # open, edit; those of others need REVIEW_EXPENSES
    REVIEW_EXPENSES = "review_expenses"  # everyone's expenses, and the expense reports
    MANAGE_INCOMES = "manage_incomes"
    # Budgets
    READ_BUDGETS = "read_budgets"  # totals and statistics
    READ_BUDGET_DETAILS = "read_budget_details"  # each expense and income behind them, exports
    ALLOCATE_BUDGETS = "allocate_budgets"
    ASSIGN_CHIEFS = "assign_chiefs"  # of the departments, for an edition
    # Events and their editions
    READ_EVENTS = "read_events"  # with what describes them: departments, types, states, teams
    CREATE_EVENTS = "create_events"  # events, and their editions
    MANAGE_EDITIONS = "manage_editions"  # name, date, capacity, HelloAsso link, deletion
    READ_SALES = "read_sales"
    WRITE_CONTENT = "write_content"  # texts, images and media library
    # Moodboard (everyone who reads the events sees it)
    MANAGE_MOODBOARD = "manage_moodboard"  # add, change and delete what is on it
    # Planning (everyone who reads the events reads it; chiefs edit the missions of their department)
    MANAGE_PLANNING = "manage_planning"  # every mission, and the volunteers
    # Ticket holders
    READ_ATTENDEES = "read_attendees"  # with their emails
    EXPORT_ATTENDEES = "export_attendees"
    MANAGE_TEAMS = "manage_teams"  # the teams, and who is in them
    # Surveys
    READ_SURVEYS = "read_surveys"
    MANAGE_SURVEYS = "manage_surveys"
    MANAGE_SURVEY_ANSWERS = "manage_survey_answers"  # read, export, lock
    # Communication
    MANAGE_INVITEES = "manage_invitees"
    MANAGE_MAILING = "manage_mailing"  # templates, campaigns, unsubscribed people
    # Administration
    READ_USERS = "read_users"  # with their emails and roles; names alone need READ_EVENTS
    MANAGE_USERS = "manage_users"  # roles included: whoever has it can get every other permission
    MANAGE_CONFIGURATION = "manage_configuration"  # departments, types, states, content fields
    MANAGE_ORGANIZATION = "manage_organization"  # join link, name and logo, HelloAsso and Brevo accounts


_ORGANIZER = frozenset(
    {
        Permission.READ_BUDGETS,
        Permission.ASSIGN_CHIEFS,
        Permission.READ_EVENTS,
        Permission.MANAGE_EDITIONS,
        Permission.MANAGE_PLANNING,
        Permission.WRITE_CONTENT,
        Permission.MANAGE_MOODBOARD,
        Permission.READ_ATTENDEES,
        Permission.MANAGE_TEAMS,
        Permission.READ_SURVEYS,
        Permission.MANAGE_SURVEYS,
        Permission.MANAGE_SURVEY_ANSWERS,
        Permission.READ_USERS,
    }
)

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.STAFF: frozenset(
        {
            Permission.SUBMIT_EXPENSES,
            Permission.ACCESS_OWN_EXPENSES,
            Permission.READ_BUDGETS,
            Permission.READ_EVENTS,
        }
    ),
    Role.ORGANIZER: _ORGANIZER,
    Role.COMMUNICATION: frozenset(
        {
            Permission.READ_EVENTS,
            Permission.READ_ATTENDEES,
            Permission.MANAGE_INVITEES,
            Permission.MANAGE_MAILING,
            # The emails show the sheets of the edition and of its teams.
            Permission.WRITE_CONTENT,
            Permission.MANAGE_TEAMS,
            Permission.MANAGE_MOODBOARD,
        }
    ),
    Role.ACCOUNTANT: _ORGANIZER
    | {
        Permission.ACCESS_OWN_EXPENSES,
        Permission.REVIEW_EXPENSES,
        Permission.MANAGE_INCOMES,
        Permission.READ_BUDGET_DETAILS,
        Permission.ALLOCATE_BUDGETS,
        Permission.READ_SALES,
        Permission.EXPORT_ATTENDEES,
    },
    Role.ADMIN: frozenset(Permission),  # everything
}


def permissions_of(roles: Iterable[Role]) -> frozenset[Permission]:
    """What someone with all these roles may do."""
    return frozenset[Permission]().union(*(ROLE_PERMISSIONS[role] for role in roles))
