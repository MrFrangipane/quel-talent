# Migration notes: legacy → new architecture

The new app has the same features as the legacy one, rebuilt as described in [architecture.md](architecture.md).
This page maps the features and lists the deliberate behaviour changes.

## Feature map

| Legacy (Angular "feature") | New route | Backend contexts |
|---|---|---|
| Mes Dépenses / proof table + editor | `/my-expenses` | finance |
| Enregistrer une dépense | `/submit-expense` | finance |
| Enregistrer une recette | `/submit-income` | finance |
| Revue des dépenses (review, edit, expense report PDF + email) | `/review-expenses` | finance |
| Statistiques (per occurrence / project / season) | `/statistics` | reporting |
| Gérer un évènement: Budget, Ventes, Pôles, Equipes, HelloAsso, Questionnaires | `/event-dashboard` | reporting, departments, ticketing, events, surveys |
| Configuration (users, departments, events, occurrences) | `/admin` | identity, departments, events, finance |
| Public questionnaire | `/expense-report/survey/:slug` (URL kept so links already sent keep working) | surveys, ticketing |
| `scripts/` (migrations, backup, attendee reset, Brevo mailing) | `uv run …` commands | — |
| "Mes Evénements" (empty placeholder) | not ported | — |

## Behaviour changes

- **Login.** The backend authenticates against Auth0 (password grant), or a mock identity provider in
  development, and issues its own JWT. The frontend no longer embeds the Auth0 SDK or any Auth0 identifiers.
- **Users and roles.** Users are local records with several roles (`staff`, `accountant`, `admin`), created on
  first login. The very first user gets every role. Every later user gets **no role** until an admin grants
  one: they see an "Accès en attente" page. `admin` passes every role check. An admin cannot remove their own
  admin role or deactivate themselves.
- **Proof review.** State changes (validate, reject…) go through a dedicated review endpoint, separate from
  editing a proof's details. Only states marked "assignable manuellement" can be set by hand. The "Payé" state
  is set only by generating an expense report. Proofs included in a report are locked.
- **Expense report PDF.** Generated with PyMuPDF (embedded Noto Sans for € and accents) instead of Qt. The
  layout is the same: summary table, then one page per proof image.
- **Expense report email.** Sent once the report is saved. If it fails, the report is kept and an accountant
  sends it again with *Renvoyer l'email*, in the result dialog or on any expense locked in the report.
- **Reads have no side effects.** GET endpoints no longer create missing rows. Department budgets and attendee
  assignments get default values on read and are saved on PUT.
- **Statistics.** "Par projet" and "Par saison" are aggregated in the frontend from per-occurrence balances,
  instead of separate endpoints.
- **Public questionnaire endpoints.** These stay anonymous by design (participants identify themselves with
  their HelloAsso order number). They are rate-limited per IP (10 requests / 60 s, 8 failed lookups / 15 min).
  Answers to questions that are not visible are dropped on the server, using the same rules as the page.
- **Mailing CLI.** The sender address is passed with `--from-email`, not hard-coded. Dry run is the default.
- **Admin screen.** Reference data (departments, events, occurrences, expense/income types, proof states) is
  managed through CRUD cards. Occurrence settings (attendance limit, ticket price, budget margin) can be edited
  there. Deleting an occurrence is a soft delete with restore.

## Data

The initial Alembic migration creates the schema and seeds the reference data: proof states *En attente*
(default), *Validé*, *Payé*, *Rejeté*, and the income types.

Legacy data is imported from a backup of the legacy app (`backup-JJ-MM-AAAA.zip`: `git-commit.txt`,
`database.sql` from `pg_dump --inserts`, `uploads.zip`) in **Configuration → Maintenance** (admins only,
`POST /api/v1/admin/legacy-import`). The import:

- **replaces** events, occurrences, departments, department budgets, expense/income types, proofs, expense
  reports, teams, attendee assignments, surveys and their answers. Legacy ids are kept, so survey links
  and report numbers stay the same. It runs in one transaction: a backup that cannot be imported changes
  nothing;
- **keeps** users and proof states. Legacy proofs are linked to the state with the same name; a legacy state
  with no match stops the import (create it first). The legacy flags are not copied: there, *Rejeté* was
  flagged "marque comme payé", which the new report generation would take for the paid state;
- **creates a user** for every legacy Auth0 subject not known yet (proof owners, department chiefs), with
  the email, names and legacy roles read from the Auth0 Management API (`read:users`, `read:roles`,
  `AUTH0_MIGRATE_ROLES`). Without access, the user is created empty and completed at their first login;
- **copies** the proof folders (same `<letters>/pageNNN.jpg` layout) and the expense report PDFs into the
  uploads folder. Report totals are the sum of their proofs or, for the early reports whose proofs were
  not linked to them yet, the total printed in the PDF. The legacy logo, placeholder image and CSV
  exports are not copied.

The import is written for the last legacy schema (Alembic revision `338838c1da00`); another revision is
imported with a warning. Locally, nginx accepts up to 4 GB on this one route
(`frontend/nginx.local.conf`).
