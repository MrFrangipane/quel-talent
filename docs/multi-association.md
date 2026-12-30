# Multi-association: plan

**Status (2026-12-30): the five steps are built.** [architecture.md](architecture.md#associations) says how it works;
this page keeps the decisions and the reasons.

Goal: several associations use the same app, each with its own people and data, and a superuser manages the
associations.

## Decisions

| Question | Decision |
|---|---|
| One app or one install per association? | One shared app, one database |
| What does the superuser see? | An association's data only if they are also a member of it |
| How do people join? | A secret link shared by an admin; they then wait for an admin to grant roles |
| Brevo | One account per association, its key stored encrypted |

The app is not in production yet: only migrations and the legacy import have to handle old data.

## What blocked it

- **Data has no owner.** Events, departments, expense and income types, proof states, volunteers, event templates,
  mail templates, mail style and mail suppressions are global. Several names are unique in the whole database, and
  `mail_style` has a single row.
- **Roles are global** (`users.roles`). `admin` has every permission, the first user to log in gets every role, and
  nothing is above admin.
- **Guards check a permission, not whose data it is.** Records are then loaded by id alone.
- **External accounts are server settings** (`app/config.py`): HelloAsso, Brevo, sender, treasurer's email.
- **Backup and legacy import** cover the whole server.
- **Branding is hardcoded:** name, logo and theme, in pages, emails and PDFs.

## Design

- **Association:** name, short address name (slug), active or not.
- **Membership:** links a user to an association and holds their roles in it. The five roles and `ROLE_PERMISSIONS`
  do not change.
- **Superuser:** a flag on the user, not a role. Gives no permission inside an association.
- **Current association:** in the page address (`/a/<slug>/planning`), so links and several tabs work. The frontend
  sends it with each request; the backend checks the membership and takes the permissions from it.
- **Isolation in one place:** every table owned by an association gets an `association_id`, even when its edition
  would tell. The database session filters on it, rather than each repository. With no association set, a query
  fails instead of returning everything.

## Steps

### 1. Associations and memberships

- Association and membership tables, superuser flag, roles moved from users to memberships.
- Migration: the existing data goes into a first association, with everyone's current roles.
- The first user to log in becomes superuser, instead of getting every role.
- The association in page addresses and requests; permissions read from the membership.

The app looks almost the same afterwards.

### 2. Isolation

- `association_id` on the owned tables, the automatic filter, and names unique per association.
- First prove by tests that the filter covers lookups by id (`session.get`), updates and deletes.
- Ids received in requests (department, volunteer, template…) must belong to the current association.
- Tests with two associations try every route across the boundary. Like `EXPECTED_ACCESS` in
  `tests/test_openapi.py`, a new route must fail until it is covered.

**No second association before this step is done.**

### 3. Screens

- Association switcher. Changing association reloads the reference data and forgets the current edition.
- Superuser page: create, rename and deactivate associations, appoint their admins.
- Join link: a random secret that admins can replace. Opening it, then logging in, creates a membership without a
  role. It must survive the login page, Google sign-in included.
- Admins see only the people of their association, never every account.
- Backup and legacy import become superuser-only.

A new association: the superuser creates it, shares its link, then appoints the first admin among those who joined.
They see only names and emails there.

### 4. Settings per association

- HelloAsso account, Brevo key and sender, treasurer's email.
- Secrets are encrypted with a new key in the server's `.env`, and never shown again once saved. That key must be kept
  apart from the backups: without it, every association has to enter its secrets again.
- One HelloAsso client and cache per association.
- The delivery worker picks the Brevo account of each email. A wrong key or a used-up quota must not hold up the
  other associations.
- Without a Brevo key, campaigns are only written to the log, as today.
- Expense reports and test emails keep the server's shared SMTP account.

### 5. Branding

Name, logo and color per association, in pages, emails and PDFs.

## Points that need care

- **No logged-in user:** public surveys, unsubscribe links, media links and the delivery worker find the association
  from the survey, the link or the email itself.
- **Direct queries:** `reporting` and `legacy_import` read or write other contexts' tables directly, so check them on
  their own. The legacy import empties tables today: it must only touch its target association.
- **Unique across the server today:** survey slugs and media keys. Survey links are public, so either slugs stay
  unique everywhere or the link says which association it is.
- **Unsubscribes** stay separate: leaving one association's emails does not affect another's.
- **Limits of the superuser rule:** a superuser could appoint themselves admin, so admins must see all the members and
  their roles. Full backups contain everyone's data.
