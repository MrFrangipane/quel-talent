import { Component, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';

import { ExpenseProofResponse, ExpenseProofsClient } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { ProofEditorComponent } from '../../shared/components/proof-editor.component';
import { ProofTableComponent } from '../../shared/components/proof-table.component';

@Component({
  selector: 'app-my-expenses',
  imports: [
    RouterLink,
    ButtonModule,
    DialogModule,
    PageFrameComponent,
    ProofEditorComponent,
    ProofTableComponent,
  ],
  template: `
    <app-page-frame title="Mes dépenses">
      <app-proof-table
        mode="user"
        [proofs]="proofs()"
        [loading]="loading()"
        (details)="selected.set($event)"
        (select)="selected.set($event)"
        (refresh)="load()"
      >
        <a routerLink="/submit-expense">
          <p-button
            icon="pi pi-plus"
            severity="contrast"
            size="small"
            ariaLabel="Enregistrer une dépense"
          />
        </a>
      </app-proof-table>
    </app-page-frame>

    <p-dialog
      header="Détails"
      [modal]="true"
      styleClass="phone-fullscreen phone-fullscreen--md"
      [visible]="!!selected()"
      (visibleChange)="!$event && selected.set(null)"
    >
      @if (selected(); as proof) {
        <app-proof-editor [proof]="proof" (saved)="onSaved($event)" />
      }
    </p-dialog>
  `,
})
export class MyExpensesComponent implements OnInit {
  private readonly client = inject(ExpenseProofsClient);
  private readonly store = inject(ReferenceDataStore);
  private readonly messageService = inject(MessageService);

  readonly proofs = signal<ExpenseProofResponse[]>([]);
  readonly loading = signal(false);
  readonly selected = signal<ExpenseProofResponse | null>(null);

  ngOnInit(): void {
    this.store.load();
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.client.get_my_expense_proofs().subscribe({
      next: (proofs) => {
        this.proofs.set(proofs);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }

  onSaved(proof: ExpenseProofResponse): void {
    this.proofs.update((proofs) => proofs.map((item) => (item.id === proof.id ? proof : item)));
    this.selected.set(null);
  }
}
