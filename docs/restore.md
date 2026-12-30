# Back up and restore

A backup has two parts that go together: the **database** and the **uploads** folder (proofs and expense report
PDFs). It covers **every organization** of the server.

Settings and secrets are not included: keep them in a password manager. `ENCRYPTION_KEY` matters most: the backup holds
the HelloAsso and Brevo accounts encrypted with it, and they must be entered again if it is lost.

## Make a backup

In the app, as a superuser: *Gérer les organisations → Télécharger la sauvegarde*. The zip contains `database.sql` and
`uploads/`. Download it regularly and keep it away from the server.

## Restore a backup

> **Restoring replaces the whole database.** Everything entered since the backup is lost, so make a new backup
> first. The import button in *Gérer les organisations* does not accept these backups: it is only for
> [the legacy app's](#import-a-legacy-backup).

The app must be the same version as the backup or newer: when it starts, it updates an older database.

These steps are for Docker Compose. Use a Bash terminal (Git Bash on Windows), from this repo, with the zip
extracted in a folder **outside** it, here `../restore`. If you changed `POSTGRES_USER` or `POSTGRES_DB`, replace
`quel_talent` accordingly.

```bash
docker compose up -d
docker compose stop backend

# Replace the database by an empty one, then fill it
docker compose exec db dropdb -U quel_talent --force quel_talent
docker compose exec db createdb -U quel_talent quel_talent
docker compose exec -T db psql -U quel_talent -d quel_talent -q -1 -v ON_ERROR_STOP=1 < ../restore/database.sql

# Files: uid 10001 is the user the backend runs as
docker compose cp ../restore/uploads/. backend:/app/uploads
docker compose run --rm --no-deps --user root backend chown -R 10001:10001 //app/uploads
docker compose up -d
```

If the `psql` command shows an error, nothing was restored: the database is empty. Fix the cause, then start again
from `dropdb`.

Then check that:

1. `/api/v1/health` answers `{"status":"ok"}`;
2. you can log in, and the latest expenses are there;
3. an expense's proof opens, and so does the PDF of an expense report.

Finally, delete `../restore`: it contains personal data.

## Import a legacy backup

For the organization's move from its previous app only. A superuser imports that app's
`backup-JJ-MM-AAAA.zip` (`git-commit.txt`, `database.sql`, `uploads.zip`) in *Gérer les organisations*, into the
organization they choose. The others are not touched.

- **Replaced:** events, editions, departments, budgets, expense and income types, proofs, expense reports, teams,
  attendee assignments, surveys and their answers. Ids are kept, so survey links and report numbers still work.
- **Deleted:** email campaigns and their history, and invite lists: they belong to the replaced editions.
- **Kept:** users, proof states and email templates. A legacy proof state with no state of the same name here stops the import:
  create it first.
- **Added:** the users the legacy data refers to. Their names, emails and roles are read from Auth0 if its
  application may use the Management API (`read:users`, `read:roles`). Otherwise they are completed at first login.

An import that fails changes nothing in the database.
