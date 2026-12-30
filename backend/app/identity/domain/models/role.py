from enum import StrEnum


class Role(StrEnum):
    """A job in the organization. What each role may do is in `ROLE_PERMISSIONS`."""

    STAFF = "staff"  # organization member: submits expenses, sees events and budget totals
    ORGANIZER = "organizer"  # prepares the editions: settings, ticket holders, teams, surveys, content
    COMMUNICATION = "communication"  # invitees and mailings, and what the emails say
    ACCOUNTANT = "accountant"  # treasurer: reviews expenses, incomes, budgets, reports
    ADMIN = "admin"  # configuration and user management; has every permission
