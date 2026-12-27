import { DatePipe } from '@angular/common';
import { Component, effect, inject, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';

import {
  MailCampaignsClient,
  MailSuppressionRequest,
  MailSuppressionResponse,
  SuppressionReason,
} from '../../../core/api/api-client';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';
import { fromApiDateTime } from '../mailing-model';

/** Emails that receive no campaign, whatever the edition: add one, or let someone receive them again. */
@Component({
  selector: 'app-suppressions-dialog',
  imports: [
    DatePipe,
    FormsModule,
    BackClosesDialogDirective,
    ButtonModule,
    DialogModule,
    InputTextModule,
    TableModule,
    TagModule,
  ],
  template: `
    <p-dialog
      header="Désinscrits"
      [modal]="true"
      [visible]="visible()"
      (visibleChange)="visible.set($event)"
      appBackCloses
      styleClass="phone-fullscreen phone-fullscreen--lg"
      [focusOnShow]="false"
    >
      <div class="flex flex-column gap-3">
        <span class="text-sm text-color-secondary">
          Ces adresses ne reçoivent plus aucune campagne, quelle que soit l'édition. « Lien » : la
          personne a cliqué sur le lien de désinscription d'un email. Les emails de test partent
          quand même (vers vous).
        </span>
        <form class="flex gap-2" (ngSubmit)="add()">
          <input
            pInputText
            name="email"
            type="email"
            class="flex-1 min-w-0"
            placeholder="adresse@example.org"
            aria-label="Adresse à désinscrire"
            [ngModel]="email()"
            (ngModelChange)="email.set($event)"
          />
          <p-button
            type="submit"
            label="Désinscrire"
            icon="pi pi-ban"
            [disabled]="!email().trim()"
            [loading]="saving()"
          />
        </form>
        <p-table
          [value]="suppressions()"
          [loading]="loading()"
          [scrollable]="true"
          scrollHeight="24rem"
          styleClass="text-sm"
        >
          <ng-template #header>
            <tr>
              <th>Email</th>
              <th>Origine</th>
              <th></th>
            </tr>
          </ng-template>
          <ng-template #body let-suppression>
            <tr>
              <td style="word-break: break-all">
                {{ suppression.email }}
                <div class="text-xs text-color-secondary">
                  {{ createdAt(suppression) | date: 'dd/MM/yyyy' }}
                </div>
              </td>
              <td>
                <p-tag
                  [value]="reasonLabel(suppression)"
                  severity="secondary"
                  styleClass="white-space-nowrap"
                />
              </td>
              <td class="text-right">
                <p-button
                  icon="pi pi-undo"
                  severity="secondary"
                  [text]="true"
                  [rounded]="true"
                  ariaLabel="Réabonner"
                  (onClick)="remove(suppression)"
                />
              </td>
            </tr>
          </ng-template>
          <ng-template #emptymessage>
            <tr>
              <td colspan="3" class="font-italic text-color-secondary">Personne.</td>
            </tr>
          </ng-template>
        </p-table>
      </div>
    </p-dialog>
  `,
})
export class SuppressionsDialogComponent {
  private readonly client = inject(MailCampaignsClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);

  readonly visible = model(false);
  /** The list changed: the contacts page shows who is unsubscribed. */
  readonly changed = output<void>();

  readonly suppressions = signal<MailSuppressionResponse[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly email = signal('');

  constructor() {
    effect(() => {
      if (this.visible()) this.load();
    });
  }

  reasonLabel(suppression: MailSuppressionResponse): string {
    return suppression.reason === SuppressionReason.Unsubscribed ? 'Lien' : 'Admin';
  }

  createdAt(suppression: MailSuppressionResponse): Date | null {
    return fromApiDateTime(suppression.created_at);
  }

  add(): void {
    if (this.saving()) return;
    this.saving.set(true);
    const body = new MailSuppressionRequest({ email: this.email().trim() });
    this.client.add_mail_suppression(body).subscribe({
      next: () => {
        this.saving.set(false);
        this.email.set('');
        this.load();
        this.changed.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.error(error);
      },
    });
  }

  remove(suppression: MailSuppressionResponse): void {
    this.confirmationService.confirm({
      header: 'Réabonner',
      message: `${suppression.email} recevra de nouveau les campagnes. À faire seulement si la personne l'a demandé.`,
      icon: 'pi pi-undo',
      acceptLabel: 'Réabonner',
      rejectLabel: 'Annuler',
      accept: () =>
        this.client.remove_mail_suppression(suppression.email).subscribe({
          next: () => {
            this.load();
            this.changed.emit();
          },
          error: (error) => this.error(error),
        }),
    });
  }

  private load(): void {
    this.loading.set(true);
    this.client.get_mail_suppressions().subscribe({
      next: (suppressions) => {
        this.loading.set(false);
        this.suppressions.set(suppressions);
      },
      error: (error) => {
        this.loading.set(false);
        this.error(error);
      },
    });
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
