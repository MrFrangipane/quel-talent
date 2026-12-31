# Deploy

- [Install on a server](#install-on-a-server)
- [First login](#first-login)
- [Add an organization](#add-an-organization)
- [Let people try the app](#let-people-try-the-app)
- [Delete an organization](#delete-an-organization)
- [Update and roll back](#update-and-roll-back)
- [Release a new version](#release-a-new-version) (maintainers)

To back up or restore data, see [restore.md](restore.md).

## Install on a server

You need Docker, a domain name pointing to the server, a reverse proxy for HTTPS, and an
[Auth0](https://auth0.com) application.

1. Set up the Auth0 application:

   - Enable the *Password* grant, for the email and password login.
   - For *Continuer avec Google*, also enable the *Authorization Code* grant and the `google-oauth2` connection,
     and add `https://your.domain/login/callback` to its *Allowed Callback URLs*.

2. Clone this repo, then `cp .env.example .env` and fill it in:

   | Setting | Value |
   |---|---|
   | `POSTGRES_PASSWORD`, `SECRET_KEY`, `ENCRYPTION_KEY` | One `openssl rand -hex 32` for each. Keep a copy of `ENCRYPTION_KEY` apart from the backups: it encrypts the HelloAsso and Brevo accounts of the organizations |
   | `AUTH0_…` | From the Auth0 application. `AUTH0_REALM` is the name of its user database |
   | `HOME_URL`, `LOGO_URL` | `https://your.domain` and `https://your.domain/logo.png` (used in emails and by the Google login) |
   | `SMTP_…` | Expense reports and test emails, for every organization. Without `SMTP_HOST`, emails are only written to the log |

   HelloAsso and Brevo accounts are not settings of the server: each organization enters its own (see
   [Add an organization](#add-an-organization)).

   The backend refuses to start with an example `SECRET_KEY` or without Auth0.

3. Create `docker-compose.override.yml`, so that only the proxy can reach the app:

   ```yaml
   services:
     backend:
       ports: ["127.0.0.1:8000:8000"]
     frontend:
       ports: !override ["127.0.0.1:8080:80"]
   ```

4. Point the proxy at both. With [Caddy](https://caddyserver.com), which also gets the certificate:

   ```
   your.domain {
       handle /api/* {
           reverse_proxy 127.0.0.1:8000
       }
       handle {
           reverse_proxy 127.0.0.1:8080
       }
   }
   ```

5. Start the app:

   ```bash
   docker compose up --build -d
   ```

6. Check that `https://your.domain/api/v1/health` answers `{"status":"ok"}`, then log in straight away (next
   section). If it does not answer, read `docker compose logs backend`.

7. Plan backups: nothing here makes them automatically. See [restore.md](restore.md#make-a-backup).

## First login

**The first person to log in becomes superuser**, so do it yourself as soon as the app is online. A superuser
manages the organizations and the backups, but sees the data of an organization only as one of its members. To add another
superuser, once they have logged in:

```bash
docker compose exec backend make-superuser someone@example.org
```

## Add an organization

1. In *Gérer les organisations* (the user menu), create it. Its address, `https://your.domain/a/<address>`, never changes.
2. Copy its link, open it yourself or send it to the organization. Whoever opens it and logs in becomes a member, without
   any role.
3. Still in *Gérer les organisations*, appoint the first administrator among those who joined.

The administrators do the rest in *Configuration*:

1. *Utilisateurs*: send the link to the others, and give them roles. A link that got out can be replaced.
2. *Organization*: logo, color, treasurer's email, HelloAsso and Brevo accounts. Without a Brevo key, campaign emails are
   only written to the log. The sender must be verified in Brevo.
3. *Évènements*: an event and an edition of it, before anyone can submit an expense.
4. *Pôles*: at least one department.
5. *Données comptables*: adapt the expense and income types, if the default ones do not suit.

## Let people try the app

In *Gérer les organisations*, create an organization with *Bac à sable* ticked: it is filled with fictional data (an edition
that is over, one being prepared). Copy its link and share it: whoever opens it and logs in can try nearly everything, but
not its configuration or its users.

- No email leaves it, its ticket sales are fictional, and HelloAsso or Brevo accounts are refused.
- Everyone in it sees what the others add, and each other's name and email. A banner says the data may be erased.
- *Réinitialiser* erases everything and fills it again, with dates counted from that day. Members, roles and the link stay.
- An organization is a sandbox from its creation or never: a real one cannot be reset.
- To close it, deactivate or delete it (*Modifier*).

## Delete an organization

In *Gérer les organisations*, *Modifier*: deactivate the organization, save, then open it again to find *Supprimer*. You will
have to type its name. A sandbox can be deleted without being deactivated.

- Everything in it goes for good, files included. [Make a backup](restore.md#make-a-backup) first if it must keep its
  accounting documents.
- The accounts of its members stay, without access to it.
- Backups made before still hold its data: delete them too if it must really disappear.
- The logos it had replaced stay on the disk, under `logos/`: nothing says whose they were.
- Links in the emails it sent (images, unsubscribe) no longer work.

## Update and roll back

[Make a backup](restore.md#make-a-backup) first. Then get the version you want and rebuild:

```bash
git fetch --tags && git checkout v1.2.0
docker compose up --build -d
```

The backend updates the database when it starts.

Going back to an older version works the same way, but does not undo database changes. If the newer version added
a migration, the older backend will not start: [restore the backup](restore.md) made before the update as well.

## Release a new version

```bash
git tag v1.2.0 && git push origin v1.2.0
```

GitHub then runs the checks and publishes two images, `quel-talent-api` and `quel-talent-web`, tagged `latest`,
with the version and with the commit. Nothing is built if a check fails. The version appears in the app's user menu.

The workflow can then ask another repo to deploy the images. This `deploy` job is skipped unless the repository
variable `INFRA_REPO` (`owner/name`) is set. It sends that repo a `deploy-app` event, and needs the secret
`INFRA_DISPATCH_TOKEN`: a fine-grained token limited to that repo, with *Contents: Read and write*.
