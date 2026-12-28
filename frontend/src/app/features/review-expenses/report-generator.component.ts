import { CurrencyPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { MessageModule } from 'primeng/message';
import { ProgressSpinnerModule } from 'primeng/progressspinner';

import {
  ExpenseReportsClient,
  GeneratedExpenseReportResponse,
  GenerateExpenseReportRequest,
} from '../../core/api/api-client';
import { showAlert } from '../../core/utils/alert';
import { apiErrorMessage } from '../../core/utils/api-error';
import { openFile } from '../../core/utils/files';
import { ReportEmailButtonComponent } from '../../shared/components/report-email-button.component';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import { ReviewQueue } from './review-queue';

/** « Générer la note de frais » for the filtered member and occurrence, and its result. */
@Component({
  selector: 'app-report-generator',
  imports: [
    NoTouchAutofocusDirective,
    CurrencyPipe,
    ButtonModule,
    DialogModule,
    MessageModule,
    ProgressSpinnerModule,
    ReportEmailButtonComponent,
  ],
  templateUrl: './report-generator.component.html',
})
export class ReportGeneratorComponent {
  readonly queue = inject(ReviewQueue);
  private readonly reportsClient = inject(ExpenseReportsClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);

  readonly generating = signal(false);
  readonly dialogVisible = signal(false);
  readonly report = signal<GeneratedExpenseReportResponse | null>(null);

  readonly ownReport = computed(() => this.queue.isMe(this.queue.member()?.id));

  readonly reportLabel = computed(() => {
    if (!this.queue.member() || !this.queue.occurrence()) {
      return 'Veuillez sélectionner une occurrence et un membre';
    }
    if (this.ownReport()) return 'Un autre trésorier doit générer votre note de frais';
    const count = this.queue.reportableCount();
    return count === 0
      ? 'Aucune dépense disponible pour générer la note de frais'
      : `Générer la note de frais et marquer les ${count} dépenses comme payées (.pdf)...`;
  });

  generate(): void {
    const member = this.queue.member();
    const occurrence = this.queue.occurrence();
    if (!member || !occurrence) return;
    this.generating.set(true);
    this.report.set(null);
    this.dialogVisible.set(true);
    this.reportsClient
      .generate_expense_report(
        new GenerateExpenseReportRequest({ user_id: member.id, occurrence_id: occurrence.id }),
      )
      .subscribe({
        next: (response) => {
          this.generating.set(false);
          this.report.set(response);
          this.queue.load();
        },
        error: (error) => {
          this.generating.set(false);
          this.dialogVisible.set(false);
          showAlert(this.confirmationService, 'Une erreur est survenue', apiErrorMessage(error));
        },
      });
  }

  onEmailed(report: GeneratedExpenseReportResponse): void {
    this.report.set(new GeneratedExpenseReportResponse({ ...report, email_sent: true }));
  }

  openPdf(reportId: number): void {
    this.reportsClient.get_expense_report_pdf(reportId).subscribe((file) => openFile(file));
  }

  copy(text: string): void {
    navigator.clipboard
      .writeText(text)
      .then(() => this.messageService.add({ severity: 'success', summary: 'Copié !' }));
  }
}
