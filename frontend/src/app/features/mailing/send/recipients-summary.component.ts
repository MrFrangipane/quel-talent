import { Component, input } from '@angular/core';
import { MessageModule } from 'primeng/message';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';

import {
  MailMissingValueResponse,
  MailRecipientsSummaryResponse,
} from '../../../core/api/api-client';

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
              destinataire(s). Corrigez le modèle ou les filtres avant d'envoyer.
            </span>
            <ul class="m-0 pl-3">
              @for (failure of data.rendering_failures; track failure.contact_key) {
                <li>{{ failure.full_name }} : {{ failure.error }}</li>
              }
            </ul>
          </div>
        </p-message>
      }
      @if (data.missing.length) {
        <p-message severity="warn" styleClass="w-full">
          <div class="flex flex-column gap-1">
            <span class="font-semibold">
              Le modèle écrit des choses qui sont vides. Vous pouvez quand même envoyer.
            </span>
            <ul class="m-0 pl-3">
              @for (value of data.missing; track $index) {
                <li>{{ describe(value) }}</li>
              }
            </ul>
          </div>
        </p-message>
      }
      @if (data.excluded_already_received || data.excluded_unsubscribed || data.excluded_declined) {
        <p-message severity="secondary" styleClass="w-full">
          <div class="flex flex-column gap-1">
            @if (data.excluded_already_received) {
              <span>{{ data.excluded_already_received }} déjà reçu(s), exclu(s).</span>
            }
            @if (data.excluded_unsubscribed) {
              <span>{{ data.excluded_unsubscribed }} désinscrit(s), exclu(s).</span>
            }
            @if (data.excluded_declined) {
              <span>{{ data.excluded_declined }} ne vien(nen)t pas, exclu(s).</span>
            }
          </div>
        </p-message>
      }
      @if (data.shared_email_count) {
        <p-message severity="info" styleClass="w-full">
          {{ data.shared_email_count }} adresse(s) servent à plusieurs personnes (billets pris
          ensemble) : chacune recevra son propre email.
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
              <div class="flex gap-1">
                @if (recipient.is_staff) {
                  <p-tag value="Staff" severity="secondary" />
                }
                @if (!recipient.has_ticket) {
                  <p-tag value="Sans billet" severity="info" />
                }
                @if (recipient.group) {
                  <p-tag [value]="recipient.group" severity="secondary" />
                }
              </div>
            </td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td colspan="4" class="font-italic text-color-secondary">
              Personne ne correspond à ces filtres.
            </td>
          </tr>
        </ng-template>
      </p-table>
    </div>
  `,
})
export class RecipientsSummaryComponent {
  readonly summary = input.required<MailRecipientsSummaryResponse>();

  describe({ source, label, recipient_count: count }: MailMissingValueResponse): string {
    const people = `${count} personne${count > 1 ? 's' : ''}`;
    if (!source) return `${people} ${count > 1 ? "n'ont" : "n'a"} pas d'équipe`;
    return `${source} : ${label} vide (${people})`;
  }
}
