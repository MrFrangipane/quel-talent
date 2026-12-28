import { Component, computed, effect, inject, input, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { SelectModule } from 'primeng/select';

import {
  InviteeLinkRequest,
  InviteeResponse,
  InviteesClient,
  MailContactResponse,
} from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';
import { BackClosesDialogDirective } from '../../shared/directives/back-closes-dialog.directive';

/** Says which invitee a ticket is for, when someone else bought it. */
@Component({
  selector: 'app-holder-link-dialog',
  imports: [FormsModule, BackClosesDialogDirective, ButtonModule, DialogModule, SelectModule],
  template: `
    <p-dialog
      header="Relier à un invité"
      [modal]="true"
      [visible]="!!holder()"
      (visibleChange)="!$event && holder.set(null)"
      appBackCloses
      styleClass="phone-fullscreen"
      [style]="{ width: '30rem' }"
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
          <div class="flex justify-content-end gap-2">
            <p-button
              label="Annuler"
              severity="secondary"
              [text]="true"
              (onClick)="this.holder.set(null)"
            />
            <p-button
              label="Relier"
              [loading]="saving()"
              [disabled]="!inviteeId()"
              (onClick)="save()"
            />
          </div>
        </div>
      }
    </p-dialog>
  `,
})
export class HolderLinkDialogComponent {
  private readonly client = inject(InviteesClient);
  private readonly messageService = inject(MessageService);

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
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }
}
