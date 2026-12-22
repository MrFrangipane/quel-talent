# Back up and restore

A backup has two parts that go together: the **database** and the **uploads** folder (proofs and expense report
PDFs). Settings and secrets are not included: keep them in a password manager.

| You have | Follow |
|---|---|
| A nightly backup, on the association's server | [Nightly backup](#nightly-backup-on-the-server) |
| A zip downloaded from the app, for the association's server | [Zip, on the server](#zip-on-the-server) |
| A zip downloaded from the app, for Docker Compose | [Zip, with Docker Compose](#zip-with-docker-compose) |
| A `backup-JJ-MM-AAAA.zip` from the legacy app | [migration-notes.md](migration-notes.md#data) |

> **Restoring replaces the whole database.** Everything entered since the backup is lost, so make a new backup
> first. The import button in *Configuration → Maintenance* is only for the legacy app's backups.

The app must be the same version as the backup or newer: when it starts, it updates an older database.

## Make a backup

- **From the app:** *Configuration → Maintenance → Télécharger la sauvegarde*. The zip contains `database.sql` and
  `uploads/`.
- **On the association's server:** automatic every night, kept 7 days in `/opt/backups`. To make one now:
  `sudo systemctl start stack-backup.service`.

The nightly backups are on the same disk as the app. Download the zip regularly and keep it somewhere else.

## Nightly backup, on the server

```bash
ssh deploy@vps.frangitron.com
sudo ls /opt/backups/postgres /opt/backups/uploads      # pick a date

cd /opt/infra
ansible-playbook playbooks/restore-db.yml -e app=quel-talent \
  -e dump=/opt/backups/postgres/quel_talent_<date>.dump -e confirm=yes
sudo tar -C /opt/stack/quel-talent -xzf /opt/backups/uploads/quel-talent_<date>.tar.gz
```

Then [check](#check).

## Zip, on the server

The playbook above does not accept this zip, whose database is in another format. From your computer:

```bash
ssh deploy@vps.frangitron.com mkdir -p restore
scp backup.zip deploy@vps.frangitron.com:restore/
ssh deploy@vps.frangitron.com
```

On the server:

```bash
cd ~/restore && unzip backup.zip
docker stop quel-talent-api

# Replace the database by an empty one, then fill it
docker exec postgres dropdb -U postgres --force quel_talent
docker exec postgres createdb -U postgres -O quel_talent quel_talent
docker exec postgres psql -U postgres -c 'REVOKE CONNECT ON DATABASE quel_talent FROM PUBLIC'
docker exec -i postgres psql -U quel_talent -d quel_talent -q -1 -v ON_ERROR_STOP=1 < database.sql

# Files: uid 10001 is the user the backend runs as
sudo rsync -a uploads/ /opt/stack/quel-talent/uploads/
sudo chown -R 10001:10001 /opt/stack/quel-talent/uploads

docker start quel-talent-api
```

[Check](#check), then delete the copy: `rm -rf ~/restore`.

## Zip, with Docker Compose

In a Bash terminal (Git Bash on Windows), from this repo, with the zip extracted in a folder **outside** it, here
`../restore`. If you changed `POSTGRES_USER` or `POSTGRES_DB`, replace `quel_talent` accordingly.

```bash
docker compose up -d
docker compose stop backend

docker compose exec db dropdb -U quel_talent --force quel_talent
docker compose exec db createdb -U quel_talent quel_talent
# The backup is written by PostgreSQL 18 tools: compose runs version 16, which does not know this setting
sed '/^SET transaction_timeout/d' ../restore/database.sql \
  | docker compose exec -T db psql -U quel_talent -d quel_talent -q -1 -v ON_ERROR_STOP=1

docker compose cp ../restore/uploads/. backend:/app/uploads
docker compose run --rm --no-deps --user root backend chown -R 10001:10001 //app/uploads
docker compose up -d
```

[Check](#check), then delete `../restore`: it contains personal data.

## Check

1. `/api/v1/health` answers `{"status":"ok"}`.
2. You can log in, and the latest expenses are there.
3. An expense's proof opens, and so does the PDF of an expense report.

If the `psql` command shows an error, nothing was restored: the database is empty. Fix the cause, then start again
from `dropdb`.
