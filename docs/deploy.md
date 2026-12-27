# Deploy

- [Install on a server](#install-on-a-server)
- [First login](#first-login)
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
   | `POSTGRES_PASSWORD`, `SECRET_KEY` | One `openssl rand -hex 32` for each |
   | `AUTH0_…` | From the Auth0 application. `AUTH0_REALM` is the name of its user database |
   | `HOME_URL`, `LOGO_URL` | `https://your.domain` and `https://your.domain/logo.png` (used in emails and by the Google login) |
   | `SMTP_…`, `ORGANIZATION_EMAIL_ADDRESS` | Without `SMTP_HOST`, emails are only written to the log |
   | `BREVO_API_KEY`, `MAILING_FROM_EMAIL`, `MAILING_FROM_NAME` | Email campaigns. The sender must be verified in Brevo. Without the key, campaign emails are only written to the log |
   | `HELLOASSO_…` | Empty: demo ticket sales |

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

**The first person to log in becomes administrator**, so do it yourself as soon as the app is online. Everyone
after that waits until an administrator gives them a role in *Configuration → Utilisateurs*.

A new installation is empty. Before anyone can submit an expense, create in *Configuration*:

1. an event and an occurrence of it (*Évènements*);
2. at least one department (*Pôles*);
3. at least one expense type (*Données comptables*).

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
