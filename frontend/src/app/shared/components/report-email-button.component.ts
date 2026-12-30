import { Component, inject, input, output, signal } from '@angular/core';
import { ButtonModule } from 'primeng/button';

import { ExpenseReportsClient } from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';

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
  private readonly messages = inject(Messages);

  readonly reportId = input.required<number>();
  readonly sent = output<void>();
  readonly sending = signal(false);

  send(): void {
    this.sending.set(true);
    this.client.send_expense_report_email(this.reportId()).subscribe({
      next: (response) => {
        this.sending.set(false);
        this.messages.success('Note de frais envoyée', response.target_emails.join(', '));
        this.sent.emit();
      },
      error: (error) => {
        this.sending.set(false);
        this.messages.error(error);
      },
    });
  }
}
