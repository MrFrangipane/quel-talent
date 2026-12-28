import { Component, inject, input, output, signal } from '@angular/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { Observable } from 'rxjs';

import {
  CheckReason,
  InviteeCheckResponse,
  InviteeLinkRequest,
  InviteeNotHoldersRequest,
  InviteesClient,
} from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';

/** How many questions are shown before "Tout voir". */
const SHORT_LIST = 3;

/** "À vérifier": the tickets that may be an invitee's. Only a person can tell, so each is a question. */
@Component({
  selector: 'app-people-checks',
  imports: [ButtonModule],
  template: `
    <section class="checks flex flex-column gap-2 p-3" aria-labelledby="checks-title">
      <strong id="checks-title">À vérifier ({{ checks().length }})</strong>
      @for (check of shown(); track check.invitee_id) {
        <div class="flex flex-wrap align-items-center gap-2 text-sm">
          <span class="flex-1" style="min-width: 16rem">{{ question(check) }}</span>
          @for (ticket of check.tickets; track ticket.attendee_id) {
            <p-button
              [label]="answer(check, ticket.full_name)"
              severity="secondary"
              [outlined]="true"
              size="small"
              [disabled]="saving()"
              (onClick)="link(check, ticket.attendee_id)"
            />
          }
          <p-button
            [label]="isBuyer(check) ? 'Aucun' : 'Non'"
            severity="secondary"
            [text]="true"
            size="small"
            [disabled]="saving()"
            (onClick)="refuse(check)"
          />
        </div>
      }
      @if (checks().length > shown().length) {
        <p-button
          [label]="'Tout voir (' + checks().length + ')'"
          [text]="true"
          size="small"
          (onClick)="all.set(true)"
        />
      }
    </section>
  `,
  styles: `
    .checks {
      border: 1px solid var(--p-orange-300);
      border-radius: var(--p-border-radius-md);
      background: var(--p-orange-50);
      color: var(--p-orange-900);
    }
  `,
})
export class PeopleChecksComponent {
  private readonly client = inject(InviteesClient);
  private readonly messageService = inject(MessageService);

  readonly checks = input.required<InviteeCheckResponse[]>();
  readonly answered = output<void>();

  readonly saving = signal(false);
  readonly all = signal(false);

  shown(): InviteeCheckResponse[] {
    return this.all() ? this.checks() : this.checks().slice(0, SHORT_LIST);
  }

  isBuyer(check: InviteeCheckResponse): boolean {
    return check.reason === CheckReason.Bought_several;
  }

  question(check: InviteeCheckResponse): string {
    const name = check.full_name || check.email;
    return this.isBuyer(check)
      ? `${name} a pris des billets, aucun à son nom. Lequel est le sien ?`
      : `${name} (${check.email}) n'a pas de billet, mais quelqu'un d'autre en a pris un à ce nom. Est-ce la même personne ?`;
  }

  answer(check: InviteeCheckResponse, holder: string): string {
    return this.isBuyer(check) ? holder : 'Même personne';
  }

  link(check: InviteeCheckResponse, attendeeId: string): void {
    this.save(
      this.client.link_invitee(
        check.invitee_id,
        new InviteeLinkRequest({ attendee_id: attendeeId }),
      ),
    );
  }

  refuse(check: InviteeCheckResponse): void {
    const ids = check.tickets.map((ticket) => ticket.attendee_id);
    this.save(
      this.client.set_invitee_not_holders(
        check.invitee_id,
        new InviteeNotHoldersRequest({ attendee_ids: ids }),
      ),
    );
  }

  private save(request: Observable<unknown>): void {
    if (this.saving()) return;
    this.saving.set(true);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.answered.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }
}
