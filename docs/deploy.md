# Deploy

- [Release a new version](#release-a-new-version) on the association's server
- [Roll back](#roll-back)
- [Install on another server](#install-on-another-server)
- [First login](#first-login)

To restore data, see [restore.md](restore.md).

## Release a new version

The server is managed by the private repo `MrFrangipane/infra-frangitron-vps`, which holds the settings
(`group_vars/all/vars.yml`) and the secrets (`vault.yml`, encrypted).

```bash
git tag v1.2.0 && git push origin v1.2.0
```

GitHub then runs the checks, builds the two images and asks the infra repo to deploy them. Nothing is built if a
check fails. The version appears in the app's user menu. The backend updates the database when it starts.

Then check that the backend is up: <https://quel-talent.frangitron.com/api/v1/health> must answer
`{"status":"ok"}`. The infra repo only checks the home page, which loads even when the backend is down. If it is
down, read its log on the server:

```bash
docker logs --tail 50 quel-talent-api
```

### The deploy token

The deploy step needs the secret `INFRA_DISPATCH_TOKEN`. When it is missing or expired, the images are built but
the `deploy` job fails. To create or renew it:

1. [Create a fine-grained token](https://github.com/settings/personal-access-tokens/new): owner `MrFrangipane`,
   *Only select repositories* → `infra-frangitron-vps`, permission *Contents: Read and write*.
2. In this repo, *Settings → Secrets and variables → Actions*, save it as the repository secret
   `INFRA_DISPATCH_TOKEN`.
3. Open the failed run and re-run its `deploy` job. The images are not built again.

## Roll back

In the infra repo's `vars.yml`, replace `:latest` with the previous version (`:v1.1.0`) in both `api_image` and
`web_image`, then push. Put `:latest` back for the next release.

This does not undo database changes. If the newer version added a migration, the older backend will not start:
[restore a backup](restore.md) made before the release as well.

## Install on another server

You need Docker, a domain name pointing to the server, a reverse proxy for HTTPS, and an
[Auth0](https://auth0.com) application with the *Password* grant enabled.

1. Clone this repo, then `cp .env.example .env` and fill it in:

   | Setting | Value |
   |---|---|
   | `POSTGRES_PASSWORD`, `SECRET_KEY` | One `openssl rand -hex 32` for each |
   | `AUTH0_…` | From the Auth0 application. `AUTH0_REALM` is the name of its user database |
   | `HOME_URL`, `LOGO_URL` | `https://your.domain` and `https://your.domain/logo.png` (used in emails) |
   | `SMTP_…`, `ORGANIZATION_EMAIL_ADDRESS` | Without `SMTP_HOST`, emails are only written to the log |
   | `HELLOASSO_…` | Empty: demo ticket sales |

   The backend refuses to start with an example `SECRET_KEY` or without Auth0.

2. Create `docker-compose.override.yml`, so that only the proxy can reach the app:

   ```yaml
   services:
     backend:
       ports: ["127.0.0.1:8000:8000"]
     frontend:
       ports: !override ["127.0.0.1:8080:80"]
   ```

3. Point the proxy at both. With [Caddy](https://caddyserver.com), which also gets the certificate:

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

4. Start, now and after each update (`git pull`):

   ```bash
   docker compose up --build -d
   ```

5. Open `https://your.domain/api/v1/health`, then log in straight away (next section).

6. Plan backups: nothing here makes them automatically. See [restore.md](restore.md#make-a-backup).

## First login

**The first person to log in becomes administrator**, so do it yourself as soon as the app is online. Everyone
after that waits until an administrator gives them a role in *Configuration → Utilisateurs*.

A new installation is empty. Before anyone can submit an expense, create in *Configuration*:

1. an event and an occurrence of it (*Évènements*);
2. at least one department (*Pôles*);
3. at least one expense type (*Données comptables*).

Coming from the legacy app? Import its backup instead: see [migration-notes.md](migration-notes.md#data).
