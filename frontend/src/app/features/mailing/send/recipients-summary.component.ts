import { Component, input } from '@angular/core';
import { MessageModule } from 'primeng/message';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';

import { MailRecipientsSummaryResponse } from '../../../core/api/api-client';

/** Who will receive the email, and what would stop the sending. */
@Component({
  selector: 'app-recipients-summary',
  imports: [MessageModule, TableModule, TagModule],
  template: `
    @let data = summary();
    <div class="flex flex-column gap-3">
      <div class="text-xl font-semibold">
        {{ data.recipient_count }} destinataire{{ data.recipient_count > 1 ? 's' : '' }}
      </div>

      @if (data.rendering_failures.length) {
        <p-message severity="error" styleClass="w-full">
          <div class="flex flex-column gap-1">
            <span class="font-semibold">
              Le modèle ne peut pas être rendu pour {{ data.rendering_failures.length }}
              participant(s). Corrigez le modèle ou les filtres avant d'envoyer.
            </span>
            <ul class="m-0 pl-3">
              @for (failure of data.rendering_failures; track failure.contact_key) {
                <li>{{ failure.full_name }} : {{ failure.error }}</li>
              }
            </ul>
          </div>
        </p-message>
      }
      @if (data.shared_email_count) {
        <p-message severity="info" styleClass="w-full">
          {{ data.shared_email_count }} adresse(s) servent à plusieurs participants : chacun recevra
          son propre email.
        </p-message>
      }

      <p-table
        [value]="data.recipients"
        [scrollable]="true"
        scrollHeight="24rem"
        [virtualScroll]="data.recipients.length > 200"
        [virtualScrollItemSize]="37"
        styleClass="text-sm"
      >
        <ng-template #header>
          <tr>
            <th>Nom</th>
            <th>Email</th>
            <th>Équipe</th>
            <th></th>
          </tr>
        </ng-template>
        <ng-template #body let-recipient>
          <tr style="height: 37px">
            <td>{{ recipient.full_name }}</td>
            <td>{{ recipient.email }}</td>
            <td>{{ recipient.team_name ?? '—' }}</td>
            <td>
              @if (recipient.is_staff) {
                <p-tag value="Staff" severity="secondary" />
              }
            </td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td colspan="4" class="font-italic text-color-secondary">
              Aucun participant ne correspond à ces filtres.
            </td>
          </tr>
        </ng-template>
      </p-table>
    </div>
  `,
})
export class RecipientsSummaryComponent {
  readonly summary = input.required<MailRecipientsSummaryResponse>();
}
