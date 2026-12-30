import { CurrencyPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { MessageModule } from 'primeng/message';
import { ProgressSpinnerModule } from 'primeng/progressspinner';

import {
  ExpenseReportsClient,
  GeneratedExpenseReportResponse,
  GenerateExpenseReportRequest,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { openFile } from '../../core/utils/files';
import { ReportEmailButtonComponent } from '../../shared/components/report-email-button.component';
import { ReviewQueue } from './review-queue';
import { DialogDirective } from '../../shared/directives/dialog.directive';

/** « Générer la note de frais » for the filtered member and edition, and its result. */
@Component({
  selector: 'app-report-generator',
  imports: [
    DialogDirective,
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
  private readonly messages = inject(Messages);

  readonly generating = signal(false);
  readonly dialogVisible = signal(false);
  readonly report = signal<GeneratedExpenseReportResponse | null>(null);

  readonly ownReport = computed(() => this.queue.isMe(this.queue.member()?.id));

  readonly reportLabel = computed(() => {
    if (!this.queue.member() || !this.queue.edition()) {
      return 'Veuillez sélectionner une édition et un membre';
    }
    if (this.ownReport()) return 'Un autre trésorier doit générer votre note de frais';
    const count = this.queue.reportableCount();
    return count === 0
      ? 'Aucune dépense disponible pour générer la note de frais'
      : `Générer la note de frais et marquer les ${count} dépenses comme payées (.pdf)...`;
  });

  generate(): void {
    const member = this.queue.member();
    const edition = this.queue.edition();
    if (!member || !edition) return;
    this.messages.clear();
    this.generating.set(true);
    this.report.set(null);
    this.dialogVisible.set(true);
    this.reportsClient
      .generate_expense_report(
        new GenerateExpenseReportRequest({ user_id: member.id, edition_id: edition.id }),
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
          this.messages.error(error);
        },
      });
  }

  onEmailed(report: GeneratedExpenseReportResponse): void {
    this.report.set(new GeneratedExpenseReportResponse({ ...report, email_sent: true }));
  }

  openPdf(reportId: number): void {
    this.reportsClient.get_expense_report_pdf(reportId).subscribe({
      next: (file) => openFile(file),
      error: (error) => this.messages.error(error, { fallback: "Impossible d'ouvrir le PDF" }),
    });
  }

  copy(text: string): void {
    this.messages.copy(text, 'Copié');
  }
}
