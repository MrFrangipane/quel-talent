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
  templateUrl: './suppressions-dialog.component.html',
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
