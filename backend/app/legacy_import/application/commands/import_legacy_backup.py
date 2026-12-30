import logging

from app.legacy_import.domain.models.legacy_import import SUPPORTED_LEGACY_REVISION, LegacyImportReport
from app.legacy_import.domain.services.legacy_mapping import map_legacy_tables, referenced_user_subs
from app.legacy_import.domain.services.ports import LegacyBackupArchive, LegacyDataStore, LegacyUserDirectory

_logger = logging.getLogger(__name__)


class ImportLegacyBackupCommand:
    """Replace the data of one organization with a backup of the legacy app.

    Every event, edition, department, budget, type, proof, expense report, team, attendee and
    survey of the organization is deleted, then the backup's rows are inserted, with their ids unless another
    organization has some of them. Users are kept: the legacy
    app's users are matched by IdP subject, and created when missing. Proof states are kept too.
    Upload folders are copied next to the existing ones.

    Runs in the caller's transaction: if anything fails, the database is left untouched (files
    already copied stay, unreferenced)."""

    def __init__(self, store: LegacyDataStore, users: LegacyUserDirectory):
        self._store = store
        self._users = users

    async def execute(self, archive: LegacyBackupArchive) -> LegacyImportReport:
        tables = await archive.read_tables()
        warnings: list[str] = []
        revision = next((row["version_num"] for row in tables.get("alembic_version", [])), "")
        if revision != SUPPORTED_LEGACY_REVISION:
            warnings.append(
                f"Révision de la base ancienne « {revision or 'inconnue'} » : l'import est prévu pour "
                f"« {SUPPORTED_LEGACY_REVISION} »"
            )

        users = await self._users.resolve(referenced_user_subs(tables))
        if users.without_profile:
            warnings.append(
                f"{users.without_profile} utilisateur(s) créé(s) sans email ni nom : profil Auth0 "
                "introuvable ou inaccessible (autre tenant, droit read:users manquant ou "
                "migration des rôles désactivée). Ils seront complétés à leur première connexion"
            )
        report_files = await archive.report_files()
        rows = map_legacy_tables(
            tables, users.user_ids, await self._store.proof_state_ids_by_name(), report_files
        )
        if "expense_reports" in await self._store.replace_all(rows):
            warnings.append(
                "Les notes de frais ont reçu de nouveaux numéros, car une autre organisation a déjà les "
                "leurs : leurs PDF gardent les anciens"
            )

        missing_reports = len(rows["expense_reports"]) - sum(
            1 for row in rows["expense_reports"] if row["pdf_filename"]
        )
        if missing_reports:
            warnings.append(f"{missing_reports} note(s) de frais sans PDF dans la sauvegarde")
        uploads = await archive.restore_uploads()
        if uploads.skipped:
            warnings.append(
                f"{len(uploads.skipped)} fichier(s) ignoré(s) : " + ", ".join(uploads.skipped[:5])
            )

        report = LegacyImportReport(
            legacy_commit=await archive.legacy_commit(),
            legacy_revision=revision,
            rows={table: len(table_rows) for table, table_rows in rows.items()},
            users_created=users.created,
            files_restored=uploads.files,
            warnings=warnings,
        )
        _logger.info("Legacy backup imported: %s", report)
        return report
