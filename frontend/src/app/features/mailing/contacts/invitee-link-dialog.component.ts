import {
  Component,
  computed,
  effect,
  inject,
  input,
  model,
  output,
  signal,
  untracked,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DialogModule } from 'primeng/dialog';
import { SelectModule } from 'primeng/select';

import {
  InviteeLinkRequest,
  InviteeResponse,
  InviteesClient,
  UninvitedHolderResponse,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { DialogFooterComponent } from '../../../shared/components/dialog-footer.component';
import { FormSnapshot } from '../../../core/utils/form-snapshot';

interface TicketOption {
  attendeeId: string;
  label: string;
}

/** Says which ticket holder an invitee is, when they bought under another email or name. */
@Component({
  selector: 'app-invitee-link-dialog',
  imports: [DialogFooterComponent, FormsModule, DialogDirective, DialogModule, SelectModule],
  template: `
    <p-dialog
      appDialog="md"
      [unsavedChanges]="snapshot.changed()"
      header="Lier à un billet"
      [visible]="!!invitee()"
      (visibleChange)="!$event && invitee.set(null)"
      [focusOnShow]="false"
    >
      @if (invitee(); as invitee) {
        <div class="flex flex-column gap-3">
          <span class="text-sm text-color-secondary">
            Pour {{ name(invitee) }}, quand le billet a été pris avec une autre adresse ou sous un
            autre nom. Les emails « équipe » iront alors à cette personne comme à un participant.
          </span>
          <p-select
            [options]="options()"
            [ngModel]="attendeeId()"
            (ngModelChange)="attendeeId.set($event)"
            optionLabel="label"
            optionValue="attendeeId"
            [filter]="true"
            filterBy="label"
            [showClear]="true"
            placeholder="Aucun billet"
            appendTo="body"
            styleClass="w-full"
            emptyMessage="Aucun billet disponible"
          />
        </div>
      }
      <ng-template #footer>
        <app-dialog-footer [saving]="saving()" (save)="save()" />
      </ng-template>
    </p-dialog>
  `,
})
export class InviteeLinkDialogComponent {
  private readonly client = inject(InviteesClient);
  private readonly messages = inject(Messages);

  readonly invitee = model<InviteeResponse | null>(null);
  /** Ticket holders nobody is linked to: the candidates besides the invitee's own tickets. */
  readonly uninvitedHolders = input<UninvitedHolderResponse[]>([]);
  readonly saved = output<void>();

  readonly attendeeId = signal<string | null>(null);
  readonly saving = signal(false);

  readonly options = computed<TicketOption[]>(() => {
    const invitee = this.invitee();
    if (!invitee) return [];
    const own = invitee.tickets.map((ticket) => ({
      attendeeId: ticket.attendee_id,
      label: `${ticket.full_name} · billet pris avec son adresse`,
    }));
    const taken = new Set(own.map((option) => option.attendeeId));
    const others = this.uninvitedHolders()
      .filter((holder) => !taken.has(holder.attendee_id))
      .map((holder) => ({
        attendeeId: holder.attendee_id,
        label: `${holder.full_name} · ${holder.email}`,
      }));
    return [...own, ...others];
  });

  readonly snapshot = new FormSnapshot(() => this.attendeeId());

  constructor() {
    effect(() => {
      const invitee = this.invitee();
      if (!invitee) return;
      untracked(() => {
        this.attendeeId.set(invitee.linked_by_hand ? (invitee.person_attendee_id ?? null) : null);
        this.snapshot.take();
      });
    });
  }

  name(invitee: InviteeResponse): string {
    return `${invitee.first_name} ${invitee.last_name}`.trim() || invitee.email;
  }

  save(): void {
    const invitee = this.invitee();
    if (!invitee || this.saving()) return;
    this.saving.set(true);
    const body = new InviteeLinkRequest({ attendee_id: this.attendeeId() ?? undefined });
    this.client.link_invitee(invitee.id, body).subscribe({
      next: () => {
        this.saving.set(false);
        this.invitee.set(null);
        this.saved.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error);
      },
    });
  }
}
