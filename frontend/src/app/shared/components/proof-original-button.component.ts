import { Component, inject, input, signal } from '@angular/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { Observable } from 'rxjs';

import { ExpenseProofsClient, FileResponse, IncomeProofsClient } from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';
import { downloadFile } from '../../core/utils/files';

/** « Ouvrir l'original »: the proof file as uploaded, in a new tab (best quality, browser zoom). */
@Component({
  selector: 'app-proof-original-button',
  imports: [ButtonModule],
  template: `
    <p-button
      label="Ouvrir l'original"
      icon="pi pi-external-link"
      severity="secondary"
      size="small"
      [text]="true"
      styleClass="white-space-nowrap flex-shrink-0"
      [loading]="opening()"
      (onClick)="open()"
    />
  `,
})
export class ProofOriginalButtonComponent {
  private readonly expenseClient = inject(ExpenseProofsClient);
  private readonly incomeClient = inject(IncomeProofsClient);
  private readonly messageService = inject(MessageService);

  readonly proofId = input.required<number>();
  readonly kind = input<'expense' | 'income'>('expense');

  readonly opening = signal(false);

  /**
   * The file needs the bearer token, so it is fetched then shown from an object URL. The tab is
   * opened before the request, while the click still counts as a user gesture (popup blockers).
   */
  open(): void {
    const tab = window.open('', '_blank');
    const request: Observable<FileResponse> =
      this.kind() === 'expense'
        ? this.expenseClient.get_expense_proof_file(this.proofId())
        : this.incomeClient.get_income_proof_file(this.proofId());
    this.opening.set(true);
    request.subscribe({
      next: (file) => {
        this.opening.set(false);
        if (!tab) {
          downloadFile(file, `justificatif-${this.proofId()}`);
          return;
        }
        const url = URL.createObjectURL(file.data);
        tab.location.href = url;
        setTimeout(() => URL.revokeObjectURL(url), 60_000);
      },
      error: (error) => {
        this.opening.set(false);
        tab?.close();
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }
}
