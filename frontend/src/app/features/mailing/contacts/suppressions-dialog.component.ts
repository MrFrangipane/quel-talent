import { DatePipe } from '@angular/common';
import { Component, effect, inject, model, output, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';

import {
  MailCampaignsClient,
  MailSuppressionRequest,
  MailSuppressionResponse,
  SuppressionReason,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { askConfirmation } from '../../../core/utils/confirm';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { fromApiDateTime } from '../../../core/utils/dates';

/** Emails that receive no campaign, whatever the edition: add one, or let someone receive them again. */
@Component({
  selector: 'app-suppressions-dialog',
  imports: [
    TooltipModule,
    DatePipe,
    FormsModule,
    DialogDirective,
    ButtonModule,
    DialogModule,
    InputTextModule,
    LoadStateComponent,
    TableModule,
    TagModule,
  ],
  templateUrl: './suppressions-dialog.component.html',
})
export class SuppressionsDialogComponent {
  private readonly client = inject(MailCampaignsClient);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);

  readonly visible = model(false);
  /** The list changed: the contacts page shows who is unsubscribed. */
  readonly changed = output<void>();

  readonly suppressions = signal<MailSuppressionResponse[]>([]);
  readonly state = new LoadState();
  readonly saving = signal(false);
  readonly email = signal('');

  constructor() {
    effect(() => {
      if (this.visible()) untracked(() => this.load());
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
        this.messages.error(error);
      },
    });
  }

  remove(suppression: MailSuppressionResponse): void {
    askConfirmation(this.confirmationService, {
      header: 'Réabonner',
      message: `${suppression.email} recevra de nouveau les campagnes. À faire seulement si la personne l'a demandé.`,
      icon: 'pi pi-undo',
      acceptLabel: 'Réabonner',
      accept: () =>
        this.client.remove_mail_suppression(suppression.email).subscribe({
          next: () => {
            this.load();
            this.changed.emit();
          },
          error: (error) => this.messages.error(error),
        }),
    });
  }

  load(): void {
    this.state.run(this.client.get_mail_suppressions(), (suppressions) =>
      this.suppressions.set(suppressions),
    );
  }
}
