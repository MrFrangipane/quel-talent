import { Component, computed, input } from '@angular/core';
import { MessageModule } from 'primeng/message';
import { TableModule } from 'primeng/table';

import { ILegacyImportResponse } from '../../../../core/api/api-client';
import { plural } from '../../../../core/utils/plural';

const TABLE_LABELS: Record<string, string> = {
  events: 'Évènements',
  event_editions: 'Éditions',
  departments: 'Pôles',
  department_budgets: 'Budgets de pôle',
  expense_types: 'Types de dépense',
  income_types: 'Types de recette',
  expense_proofs: 'Justificatifs de dépense',
  income_proofs: 'Justificatifs de recette',
  expense_reports: 'Notes de frais',
  attendee_teams: 'Équipes',
  attendees: 'Participants (staff, équipes)',
  surveys: 'Questionnaires',
  survey_responses: 'Réponses aux questionnaires',
};

/** What a finished import brought in: files, accounts, warnings and rows per table. */
@Component({
  selector: 'app-legacy-import-report',
  imports: [MessageModule, TableModule],
  host: { class: 'flex flex-column gap-3' },
  template: `
    <p-message severity="success" icon="pi pi-check">
      Sauvegarde importée :
      {{ plural(report().files_restored, 'fichier restauré', 'fichiers restaurés') }},
      {{ plural(report().users_created, 'utilisateur créé', 'utilisateurs créés') }}.
    </p-message>
    @for (warning of report().warnings; track warning) {
      <p-message severity="warn" icon="pi pi-info-circle">{{ warning }}</p-message>
    }
    <p-table [value]="rows()" size="small" [stripedRows]="true">
      <ng-template #header>
        <tr>
          <th>Données</th>
          <th class="text-right">Lignes importées</th>
        </tr>
      </ng-template>
      <ng-template #body let-row>
        <tr>
          <td>{{ row.label }}</td>
          <td class="text-right">{{ row.count }}</td>
        </tr>
      </ng-template>
    </p-table>
    <small class="text-color-secondary">
      Version de l'ancienne application : {{ report().legacy_commit || 'inconnue' }} (révision de
      base {{ report().legacy_revision || 'inconnue' }})
    </small>
  `,
})
export class LegacyImportReportComponent {
  readonly plural = plural;
  readonly report = input.required<ILegacyImportResponse>();
  readonly rows = computed(() =>
    Object.entries(this.report().rows).map(([table, count]) => ({
      label: TABLE_LABELS[table] ?? table,
      count,
    })),
  );
}
