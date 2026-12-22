import { Component, inject, input, output, signal } from '@angular/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';

import { ExpenseReportsClient } from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';

/** « Renvoyer l'email »: sends an expense report again to the organization and the member. */
@Component({
  selector: 'app-report-email-button',
  imports: [ButtonModule],
  template: `
    <p-button
      label="Renvoyer l'email"
      icon="pi pi-send"
      severity="secondary"
      size="small"
      [outlined]="true"
      [loading]="sending()"
      (onClick)="send()"
    />
  `,
})
export class ReportEmailButtonComponent {
  private readonly client = inject(ExpenseReportsClient);
  private readonly messageService = inject(MessageService);

  readonly reportId = input.required<number>();
  readonly sent = output<void>();
  readonly sending = signal(false);

  send(): void {
    this.sending.set(true);
    this.client.send_expense_report_email(this.reportId()).subscribe({
      next: (response) => {
        this.sending.set(false);
        this.messageService.add({
          severity: 'success',
          summary: 'Note de frais envoyée',
          detail: response.target_emails.join(', '),
        });
        this.sent.emit();
      },
      error: (error) => {
        this.sending.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }
}
