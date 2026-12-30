import { Component, inject, OnInit, signal, viewChild } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';

import { ExpenseProofResponse, ExpenseProofsClient } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { LayoutService } from '../../core/layout.service';
import { LoadState } from '../../core/utils/load-state';
import { ProofEditorComponent } from '../../shared/components/proof-editor.component';
import { ProofTableComponent } from '../../shared/components/proof-table.component';
import { DialogDirective } from '../../shared/directives/dialog.directive';

@Component({
  selector: 'app-my-expenses',
  imports: [
    DialogDirective,
    ButtonModule,
    DialogModule,
    ProofEditorComponent,
    ProofTableComponent,
    RouterLink,
  ],
  template: `
    <app-proof-table
      mode="user"
      [compact]="layout.isMobile()"
      [proofs]="proofs()"
      [state]="state"
      (details)="selected.set($event)"
      (select)="selected.set($event)"
      (refresh)="load()"
    >
      <p-button
        label="Ajouter une dépense"
        icon="pi pi-plus"
        size="small"
        routerLink="/submit-expense"
      />
    </app-proof-table>

    <p-dialog
      appDialog="proof"
      header="Détails"
      [unsavedChanges]="editor()?.dirty() ?? false"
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
  readonly layout = inject(LayoutService);

  readonly proofs = signal<ExpenseProofResponse[]>([]);
  readonly state = new LoadState();
  readonly selected = signal<ExpenseProofResponse | null>(null);
  /** The open proof's form: closing the dialog asks before dropping its edits. */
  readonly editor = viewChild(ProofEditorComponent);

  ngOnInit(): void {
    this.store.load();
    this.load();
  }

  load(): void {
    this.state.run(this.client.get_my_expense_proofs(), (proofs) => this.proofs.set(proofs));
  }

  onSaved(proof: ExpenseProofResponse): void {
    this.proofs.update((proofs) => proofs.map((item) => (item.id === proof.id ? proof : item)));
    this.selected.set(null);
  }
}
