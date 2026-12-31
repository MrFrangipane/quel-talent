# Architecture

One FastAPI backend, one Angular frontend, one database, and one folder of uploaded files.

```
browser ──► /api/*  ──► backend (FastAPI) ──► PostgreSQL (SQLite in development)
        └─► the rest ─► frontend (static)     ├──► uploads folder: proofs, expense report PDFs
                                              └──► Auth0, HelloAsso, SMTP, Brevo (each optional in development)
```

## Backend: one package per context

| `backend/app/…` | Owns |
|---|---|
| `organizations` | Organizations, their join link, accounts (HelloAsso, Brevo), name, logo and color |
| `sandbox` | Organizations to try the app in: sample data and reset |
| `erasure` | Deletes all an organization holds, rows and files |
| `identity` | Users, their memberships and roles, login |
| `events` | Events and their editions |
| `content` | What an edition says about itself, and the fields it adds to its sheets and its teams' |
| `departments` | Departments (« pôles ») and their budget per edition |
| `finance` | Expense and income proofs, review, expense reports |
| `ticketing` | HelloAsso sales, attendees, teams |
| `planning` | The missions of an edition and who is on them, its tasks |
| `surveys` | Questionnaires and the public answer page |
| `reporting` | Read-only: budgets and statistics |
| `maintenance` | Backup download |
| `legacy_import` | One-off import from the legacy app |
| `mailing` | Email campaigns to the attendees of an edition, sent through Brevo |
| `media` | Images and PDFs of an edition, shown by its emails |
| `moodboard` | The moodboard of an edition: images, rectangles, texts |
| `shared` | Database session, errors, email, templates, HelloAsso client |

## Layers

Every context has the same layers. Imports only go towards `domain`:

```
api ──► application ──► domain ◄── infrastructure
```

| Layer | Contains | Rule |
|---|---|---|
| `domain` | Models with their business rules, and the interfaces of what they need (repositories, services) | No FastAPI, no SQLAlchemy |
| `application` | One class per use case (`…Command`, `…Query`) with an `execute()` | Raises the errors of `shared/domain/errors.py` (`NotFound`, `PermissionDenied`…), never HTTP ones |
| `infrastructure` | Implementations: SQLAlchemy, files, PDF, Auth0… | Database rows are converted to domain models |
| `api` | Routers: read the request, check the role, run one use case | No business rule |

`dependencies.py` connects the interfaces to their implementations, and `shared/http_errors.py` turns domain errors
into HTTP answers.

**Errors** are answered as `{"code": "already_exists", "detail": "Un pôle porte déjà ce nom"}`. The code is stable, the
message may be reworded: code that reacts to an error tests its `code`, never its `detail`. The code is the one of the
error's class; give a more precise one (`NotFound("…", code="invalid_link")`) when the frontend must tell it from the
others. A plain `not_found` is technical: users read the frontend's words instead of its message.

**Finance rules.** Who may edit an expense, what a review requires and what goes into an expense report are
decided in `finance/domain/models/`, and tested alone in `tests/test_finance_rules.py`.

Nobody decides on their own money, admins included: someone else reviews an accountant's expenses and generates their
expense report. For their own expenses, accountants have the rights of any owner, so they cannot change one once it is
validated. The last reviewer and the date are saved on the proof (`reviewed_by_user_id`, `reviewed_at`).

A proof becomes "Payé" only when an expense report is generated with it. From then on it is locked.

**Amounts** are exact: `Decimal` in Python, `Numeric(12, 2)` in the database, never `float`. Use the types of
`shared/application/money.py` in requests and responses, and `MONEY` for a column. HelloAsso ticket sales are
the exception: they are computed for display and not stored.

**Times** are saved in UTC and shown in French time: `utc_now()` and `to_french_time()` (`shared/domain/clock.py`) in
the backend, `fromApiDateTime()` (`core/utils/dates.ts`) in the frontend.

**Between contexts.** A context declares what it needs from another one (for example `FinanceDirectory`) and a class
in `infrastructure/gateways/` asks the other context. Three deliberate exceptions:

- `content` is shared vocabulary: `mailing` and `ticketing` import its models, requests and repository, since teams and
  emails are made of the same sheets and fields.
- Two small ones in `application`: `content` reads the events' repositories, and `mailing` uses the email rules of
  `ticketing`.
- `reporting` and `legacy_import` read or write the other contexts' tables directly, and `planning` reads the editions'
  to count what is to do in every organization (`SqlAlchemyTodoRepository`).

**Public questionnaires** need no account: participants identify themselves with their HelloAsso order number. These
routes are rate-limited per client, and the server drops answers to questions the participant could not see.

## Organizations

Everything that belongs to an organization has an `organization_id`, and code hardly ever mentions it
(`shared/persistence/organization_scope.py`):

- **The table** inherits `OrganizationOwned`, even when its parent row already says whose it is.
- **Reading, updating, deleting**: the session adds the filter by itself, lookups by id included. Creating fills
  `organization_id` in. A row of another organization does not exist: routes answer exactly as for an unknown id.
- **The current organization** is entered by the guard of the route. Without a user, it comes from the survey, the link or
  the email being handled (`enter_organization`). With none entered, a query on an owned table is an error, not
  everyone's data; what really covers the server says so with `every_organization`.
- **Names** are unique per organization. Survey addresses and media tokens are public, so they stay unique everywhere.

`tests/test_organization_isolation.py` calls every route as another organization, and fails for a route it does not cover.

**Accounts.** The HelloAsso and Brevo secrets are encrypted with `ENCRYPTION_KEY` and never sent to the browser. The
delivery worker takes turns between organizations, and a refused key only pauses its own.

**Sandboxes** are organizations to try the app in, marked at their creation (`Organization.is_sandbox`). `app/sandbox` fills
them through the commands of the other contexts, and erases them; nothing depends on it. The rest of the app only knows the
mark: roles given on joining, `SandboxTicketingCatalog`, `UnsentEmailSender`. A reset is one transaction; files are deleted
after it. `tests/test_sandbox.py` fails for a table without sample data: add some to `sample_data.py`.

**Deletion** (`app/erasure`) goes through every `OrganizationOwned` table, so a new one needs nothing. A new kind of *file*
does: add it to `OrganizationFiles`. Files another organization also uses are kept. Accounts stay, as people may be in
several organizations; only the fictional ones of a sandbox go.

**In the frontend**, the organization is in the address: `/a/<slug>/planning`. The router works inside `/a/<slug>`
(`APP_BASE_HREF`), so routes and links never mention it. `core/organization/organization-path.ts` reads it once: changing
organization loads the app again, so no store can keep the previous one's data. Pages show one organization at a time;
of the others, the user menu only says how much is to do (`GET /my-todo-counts`: numbers, never content). Pages of no organization (login, public
questionnaire, join link, superuser page) have their own routes, `globalRoutes`.

## Users and roles

Auth0 checks the login (or a mock provider in development), then the backend issues its own token. A user is a member
of any number of organizations, with their own roles in each (several are possible). Opening the join link of an
organization makes someone a member without a role, until an administrator grants one. Administrators cannot remove their
own `admin` role or deactivate themselves.

A **superuser** (the first user to log in, then `make-superuser`) manages the organizations, the backups and the legacy
import. It is not a role: they see the data of an organization only as one of its members. Of the others they see the
members' names and emails, to appoint an administrator.

| Role | In the app | For |
|---|---|---|
| `staff` | Membre | Their own expenses; sees the events, the budget totals and who the chiefs are |
| `organizer` | Organisateur | Edition settings, planning, ticket holders, teams, surveys and their answers, content, moodboard, department chiefs |
| `communication` | Communication | Invitees, campaigns and email templates, with the content and teams the emails show, moodboard |
| `accountant` | Comptable | Expenses, incomes, budgets, sales, and all an organizer does |
| `admin` | Admin | Everything in the organization, its users and configuration included |

Only `staff` (and `admin`) can submit expenses, so give it along with the others. Members get the names of the other
users (`/users/names`), never their emails or roles.

Code never checks a role, only a permission (`identity/domain/models/permission.py`). `ROLE_PERMISSIONS`, in the same
file, is the only place that says what each role may do; a user has the permissions of all their roles, and `admin` has
every one. The API sends them with the user, and the frontend hides what they do not allow (`AuthService.can`,
`permissionGuard`). `tests/test_openapi.py` lists the permission of every route and the roles that have it, so a change
of access is always deliberate.

## One request

1. The `X-Organization` header says which organization the request is about. The router's guard (for example
   `require_permission(Permission.REVIEW_EXPENSES)`) checks the token, then the user's permissions in it.
2. The use case works in a single transaction, saved when the request ends and cancelled on any error.
3. An email cannot be taken back, so generating an expense report saves first (`UnitOfWork`), then sends.

## People: invitees and ticket holders

*Personnes* shows one row per person: an invitee, a HelloAsso ticket holder, or both when they are matched
(`ticketing/domain/services/invitee_matching.py`). HelloAsso only gives the buyer's email, so the friends of a buyer
are known by name only. An invitee is a holder when someone said so, when their email bought a single ticket, or when
one of the tickets it bought has their name. Anything less sure is never matched, but asked about (`checks()`, « À
vérifier »); the answer is saved on the invitee (`linked_attendee_id`, `other_attendee_ids`).

Only ticket holders have a team or are staff. The invite list and the emails are for the communication role (and
admins): organizers and accountants get the same tab with the ticket holders and their teams.

## Planning

A **mission** belongs to an edition, with or without a day and a time. Its people are members of the
organization: someone needs an account, and a role, to be put on a mission. Whoever leaves stays on their past ones.

- **Nights.** `day` is the day a mission is planned under. A start before 05:00 is in the night that follows it, and an end
  at or before the start is on the next day: use `Mission.starts_at` and `ends_at`, never `day` and `start` alone.
- **Access.** Everyone with `read_events` reads the planning. `manage_planning` edits all of it; the chief and deputies of a
  department edit its missions, for the edition they lead it in. As this depends on the mission, the commands check it
  (`PlanningEditor`), not the guard of the route.

- **Series.** A period cut into shifts (`Mission.split`) creates ordinary missions: nothing links them afterwards.
- **Tasks.** What is due before a date, when a mission happens at a time. One person is in charge, a member too. Rights
  are those of the missions, and whoever is in charge may also tick their task (`TaskAccess`).
- **Premade lists.** An `EventTemplate` holds tasks and missions dated from the day of the event (`days_before`), kept in
  *Configuration › Listes*. The frontend gives its lines their dates, shows them, and creates those that were kept
  (`add_template_items`: all or none). A mission line with `every_minutes` is cut into shifts then. Nothing links
  them afterwards. The screens are in `features/templates/`.
- **On paper.** `planning/:editionId/print` is the planning by moment or by person (with their open tasks), in A4. The
  print rules that hide the app around a page are in `styles.scss`.
- **Gaps and conflicts** are worked out by the frontend (`planning-model.ts`), from the missions it already has. They only
  inform: nothing is refused because of them.

## Moodboard

A canvas without limits in *Gérer un évènement*, with pasted images, rectangles and texts (`features/moodboard/`).
Everyone with `read_events` sees it, `manage_moodboard` changes it. One row per item (`moodboard_items`, whose `kind`
says which columns are filled): two people changing different items never overwrite each other, and for the same one the
last change stays.

- **Live.** Changes are saved by the ordinary routes, then told to the other open pages through a socket
  (`/editions/{id}/moodboard/live`, `api/live_router.py`), once the transaction is committed (`LiveBoardAudience`). The page
  a change comes from says so with the `X-Page` header, and is not told. The socket also carries the cursors and what is
  being moved, which are never stored. Its messages are in `live_dto.py` and `moodboard-live-model.ts`: both are written by hand.
  - It keeps no database session: the pool has five connections. Access is checked when it opens, then every minute.
  - `LiveBoards` is in the memory of the process: with several workers (`WEB_CONCURRENCY`), people would only see those of
    the same one. Postgres `LISTEN/NOTIFY` could then pass the messages between them.
  - **Holds.** What someone moves, resizes or writes is theirs meanwhile (`LiveBoard`), for 30 seconds after the last
    sign of it. Only the screens respect it, the routes do not check it: without a socket, one can still work.
  - **In the browser**, `MoodboardLive` is the socket and `MoodboardStore` shows the changes, except on what is being
    changed there: the list is then asked for again once it is saved, as after a lost connection.
- **Canvas.** Our own, without a library. `appPanZoom` (`shared/directives/pan-zoom.directive.ts`) handles the gestures
  and knows nothing about the moodboard (the proof viewer uses it too): it pans, zooms with the wheel or two fingers, and
  tells an item how far it is dragged (`follow()`). The widget selects, moves and resizes;
  `MoodboardStore` holds the items, saves each change and undoes it (`moodboard-history.ts`). During a gesture only CSS
  variables change, so that hundreds of images stay smooth.
- **Rectangles carry what is on them**: the smaller items whose center is inside, and what those carry. Nothing about it
  is stored, it only depends on where things are (`movedWith()`).
- **Stacking** is not stored either: rectangles, the largest below, then images, then texts.
- **Undoing** (`undo()`) is kept by the page, for what was done there since it was opened, except on
  what someone else changed since. A deleted item keeps its row
  (`deleted_at`) and its files, so that it can be restored; the next deletion purges those older than a day.
- **Full screen** only changes the CSS of the widget, which stays the same component: in a dialog it would be another one,
  without what can be undone. Not the browser's own full screen either, which hides the messages and the tooltips, as
  they are in `<body>`. When its size changes, `appPanZoom` keeps what was in the middle there (`keepsCenter`).
- **On a phone** (`LayoutService.isMobile`), everyone only looks: dragging moves the view.
- **Images** are not in the media library, which is for emails. They are kept in WebP under `uploads/moodboard/`, in two
  sizes: small ones, and large ones only for what is on screen when zoomed in. Without that, hundreds of large images
  freeze the page.
- **Addresses** (`/api/v1/public/moodboard-images/<token>/<size>`) need no account, as an `<img>` cannot send the login
  token: the random token protects them.

## Home page

*Accueil* (`/home`) is what concerns the user, in every edition: *Aperçu*, *À faire* (`GET /my-missions` and
`GET /my-tasks`, in one list by date) and *Dépenses*. Two rules:

- All its tabs fit on a phone without scrolling: four at most, with short names.
- *Aperçu* only summarises the other tabs. Figures about an edition belong in *Gérer un évènement*.

## Email campaigns

Someone with the communication role writes a template (the whole email in MJML, with Jinja variables, rendered in a sandbox), picks the
attendees of an edition, and confirms. The request renders every email and saves them as a queue in
`mail_deliveries`; nothing is sent during the request.

**Content.** An edition (`edition_contents`) and each of its teams (`attendee_teams`) have the same sheet: name,
colors, banner, logo, description. An admin adds fields to it (`content_fields`: one list for the teams, one for the
edition); the values are saved by field key, and the key is the variable's name, so it never changes. Staff and
accountants fill the sheets in, in *Contenu*, which is also where teams are created.

**Templates** read the sheets as `team` (the recipient's), `teams` (all of them) and `edition`. Nothing is filled in
silently: a fallback is written in the template (`{{ team.banner or edition.banner }}`), and `|readable` gives the
black or white that can be read on a color. An empty value writes nothing and is reported, with the number of people,
before sending; it does not stop it. Someone without a team has an empty, false `team`. A field the edition does
not have does stop it. The unsubscribe footer (`resources/mailing-templates/footer.mjml`) ends every email.

**Editor.** `app-mjml-editor` is a plain textarea over a layer of colored text (`mjml-tokens.ts` cuts it), without a
library: colors are all it adds, and undo, accents and phone keyboards stay the browser's. Both must wrap alike, so a
token only changes colors, never the font or the spacing. For completion or line numbers, take CodeMirror instead.

**Look of the emails.** Font, text size and colors come from, the first that says so: the template's own MJML, the
edition's colors, the style an admin set for every email (`mail_style`), the app's own (`MailStyle`). The renderer
writes them (`style.mjml`) at the start of the template's `<mj-head>`, so a template holds only what is different.
With the edition's name (`edition.name`, its own unless *Contenu* gives another one for emails), they are the one
exception to "nothing is filled in silently": `edition.color`, `edition.background_color` and
`edition.text_color` always have a value. A team's colors are used only where the template writes them.

One template can be chosen to show the teams' sheets, and one the edition's, while they are filled in
(`mail_templates.preview_scope`); without one, `content-preview.mjml` does.

**Media library** (`media`). Images and PDFs of an edition, in `uploads/media/`, shown by emails through
`/api/v1/public/media/<token>/<name>`: no account needed, the random token protects the address. A file never
changes; a new version is a new file, so emails already sent keep the old one. Images are resized to 1200px and
lose their metadata. A file used by a sheet or a template cannot be deleted. Each file has a `key`, made from its
name and unique across the editions, since templates belong to none: a template writes `{{ media.plan }}`, replaced
by the address when the email is written, so no template holds the address of a server.

A background task in each backend process (`mailing/infrastructure/worker/`, started by `main.py`) sends the
queue one email at a time:

1. **Claim, save, then send.** An email is marked as being sent and saved before it goes to Brevo, so two
   processes (`WEB_CONCURRENCY`) never send the same one.
2. **Short transactions.** Each step opens its own database session; none is held while Brevo answers.
3. **Failures** are retried up to `MAILING_MAX_ATTEMPTS`, then shown on the campaign page with Brevo's message.
   An email stuck for 5 minutes (a process that stopped mid-send) is queued again: if Brevo had already
   accepted it, that person gets it twice, which is better than never.

Without a Brevo account in the organization, emails are only written to the log, and the *Mailing* pages say so.
`MAILING_WORKER_ENABLED=false` turns the task off (the tests do).

## Frontend

| `frontend/src/app/…` | Contains |
|---|---|
| `core/` | API client, current organization, login, guards, and stores shared by the pages (current edition, reference data) |
| `layout/` | Menu and page shell |
| `features/` | One folder per page, loaded on demand (`app.routes.ts`) |
| `shared/` | Components used by several pages |

A page or tab component loads the data and hands it to small components next to it; calculations and chart
settings live in plain `.ts` files (see `features/event-dashboard/departments/`). The admin cards extend
`EditableCard`, which does the loading, saving and messages. When a page has too much for one component, services provided by it hold
the state and the actions, and its parts inject them (see `features/people/`).

The help for users (`frontend/help`) is a static site of its own, built into the same image and served at `/help/`. The user
menu opens it; a route with `data.help` also has a « ? » to its page, or to that of
the open tab (`data.helpTabs`). See its [README](../frontend/help/README.md).

Components are standalone and keep their state in signals. `core/api/api-client.ts` is generated from the
backend: see [API client](../README.md#api-client).

## Adding a feature

1. `domain`: the model and its repository interface.
2. `infrastructure/persistence`: the table (`OrganizationOwned`) and the repository. Import a new table module in `alembic/env.py`,
   then run `uv run migrate-create "message"` and review the result.
3. `application`: one command or query per action.
4. `api`: the route, with an `operation_id` (it names the method of the generated client) and a permission. Include a
   new router in `main.py`, and add the route to `EXPECTED_ACCESS` in `tests/test_openapi.py` and to `tests/test_organization_isolation.py`.
5. A test in `backend/tests/`, going through the API.
6. Regenerate the API client, then build the page in `features/`.
7. Present it to users in the [help](../frontend/help/README.md).
