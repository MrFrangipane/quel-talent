import { Component, computed, effect, inject, input, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DialogModule } from 'primeng/dialog';
import { SelectModule } from 'primeng/select';

import {
  InviteeLinkRequest,
  InviteeResponse,
  InviteesClient,
  MailContactResponse,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { DialogDirective } from '../../shared/directives/dialog.directive';
import { DialogFooterComponent } from '../../shared/components/dialog-footer.component';

/** Says which invitee a ticket is for, when someone else bought it. */
@Component({
  selector: 'app-holder-link-dialog',
  imports: [DialogFooterComponent, FormsModule, DialogDirective, DialogModule, SelectModule],
  template: `
    <p-dialog
      appDialog="md"
      [unsavedChanges]="!!inviteeId()"
      header="Relier à un invité"
      [visible]="!!holder()"
      (visibleChange)="!$event && holder.set(null)"
      [focusOnShow]="false"
    >
      @if (holder(); as holder) {
        <div class="flex flex-column gap-3">
          <span class="text-sm text-color-secondary">
            Le billet au nom de {{ holder.full_name }} est celui de cet invité. Les deux lignes n'en
            feront plus qu'une, et ses emails iront à l'adresse de l'invité.
          </span>
          <p-select
            [options]="options()"
            [ngModel]="inviteeId()"
            (ngModelChange)="inviteeId.set($event)"
            optionLabel="label"
            optionValue="id"
            [filter]="true"
            filterBy="label"
            placeholder="Choisir un invité"
            ariaLabel="Invité"
            appendTo="body"
            styleClass="w-full"
            emptyMessage="Tous les invités ont déjà leur billet"
          />
        </div>
      }
      <ng-template #footer>
        <app-dialog-footer
          saveLabel="Relier"
          [saving]="saving()"
          [disabled]="!inviteeId()"
          (save)="save()"
        />
      </ng-template>
    </p-dialog>
  `,
})
export class HolderLinkDialogComponent {
  private readonly client = inject(InviteesClient);
  private readonly messages = inject(Messages);

  readonly holder = model<MailContactResponse | null>(null);
  readonly invitees = input<InviteeResponse[]>([]);
  readonly saved = output<void>();

  readonly inviteeId = signal<number | null>(null);
  readonly saving = signal(false);

  /** The invitees whose own ticket is not known yet. */
  readonly options = computed(() =>
    this.invitees()
      .filter((invitee) => !invitee.person_attendee_id)
      .map((invitee) => ({
        id: invitee.id,
        label: `${invitee.first_name} ${invitee.last_name} · ${invitee.email}`
          .trim()
          .replace(/^· /, ''),
      })),
  );

  constructor() {
    effect(() => {
      this.holder();
      this.inviteeId.set(null);
    });
  }

  save(): void {
    const holder = this.holder();
    const inviteeId = this.inviteeId();
    if (!holder || !inviteeId || this.saving()) return;
    this.saving.set(true);
    const body = new InviteeLinkRequest({ attendee_id: holder.attendee_id });
    this.client.link_invitee(inviteeId, body).subscribe({
      next: () => {
        this.saving.set(false);
        this.holder.set(null);
        this.saved.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error);
      },
    });
  }
}
