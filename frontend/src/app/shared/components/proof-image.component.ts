import { Component, effect, inject, input, OnDestroy, signal, untracked } from '@angular/core';
import { Observable } from 'rxjs';
import { ProgressSpinnerModule } from 'primeng/progressspinner';

import { ExpenseProofsClient, FileResponse, IncomeProofsClient } from '../../core/api/api-client';

/**
 * One page of a proof. The page endpoints need the bearer token, so the image is fetched through
 * the API client and shown from an object URL.
 */
@Component({
  selector: 'app-proof-image',
  imports: [ProgressSpinnerModule],
  template: `
    @if (url()) {
      <img [src]="url()" [alt]="'Page ' + (page() + 1)" [style.max-height]="maxHeight()" />
    } @else if (failed()) {
      <i class="pi pi-image text-4xl text-color-secondary"></i>
    } @else {
      <p-progress-spinner strokeWidth="4" [style]="{ width: '2rem', height: '2rem' }" />
    }
  `,
  styles: `
    :host {
      display: flex;
      justify-content: center;
      align-items: center;
    }
    img {
      max-width: 100%;
      object-fit: contain;
    }
  `,
})
export class ProofImageComponent implements OnDestroy {
  private readonly expenseClient = inject(ExpenseProofsClient);
  private readonly incomeClient = inject(IncomeProofsClient);

  readonly proofId = input.required<number>();
  readonly page = input(0);
  readonly thumbnail = input(false);
  readonly kind = input<'expense' | 'income'>('expense');
  readonly maxHeight = input('none');

  readonly url = signal<string | null>(null);
  readonly failed = signal(false);

  constructor() {
    effect((onCleanup) => {
      const request: Observable<FileResponse> =
        this.kind() === 'expense'
          ? this.expenseClient.get_expense_proof_page(this.proofId(), this.page(), this.thumbnail())
          : this.incomeClient.get_income_proof_page(this.proofId(), this.page(), this.thumbnail());
      // `revoke` reads `url`: keep it out of the effect's dependencies, or every loaded image
      // would re-trigger the effect (revoke → refetch → set → revoke …).
      untracked(() => {
        this.revoke();
        this.failed.set(false);
      });
      const subscription = request.subscribe({
        next: (file) => this.url.set(URL.createObjectURL(file.data)),
        error: () => this.failed.set(true),
      });
      onCleanup(() => subscription.unsubscribe());
    });
  }

  ngOnDestroy(): void {
    this.revoke();
  }

  private revoke(): void {
    const url = this.url();
    if (url) URL.revokeObjectURL(url);
    this.url.set(null);
  }
}
