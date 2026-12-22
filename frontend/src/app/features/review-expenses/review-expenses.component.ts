import { CurrencyPipe, DatePipe } from '@angular/common';
import { Component, computed, effect, inject, OnInit, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { FieldsetModule } from 'primeng/fieldset';
import { FloatLabelModule } from 'primeng/floatlabel';
import { InputTextModule } from 'primeng/inputtext';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { SelectModule } from 'primeng/select';
import { SelectButtonModule } from 'primeng/selectbutton';
import { ToolbarModule } from 'primeng/toolbar';
import { TooltipModule } from 'primeng/tooltip';

import {
  ExpenseProofResponse,
  ExpenseProofsClient,
  ExpenseReportsClient,
  GeneratedExpenseReportResponse,
  GenerateExpenseReportRequest,
  ProofStateResponse,
  ReviewExpenseProofRequest,
  UserResponse,
} from '../../core/api/api-client';
import { CurrentOccurrenceStore } from '../../core/current-occurrence.store';
import { LayoutService } from '../../core/layout.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { showAlert } from '../../core/utils/alert';
import { apiErrorMessage } from '../../core/utils/api-error';
import { openFile } from '../../core/utils/files';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { ProofEditorComponent } from '../../shared/components/proof-editor.component';
import { ProofOriginalButtonComponent } from '../../shared/components/proof-original-button.component';
import { ProofTableComponent } from '../../shared/components/proof-table.component';
import { ProofViewerComponent } from '../../shared/components/proof-viewer.component';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';

type Severity =
  'success' | 'info' | 'warn' | 'danger' | 'help' | 'primary' | 'secondary' | 'contrast';

@Component({
  selector: 'app-review-expenses',
  imports: [
    NoTouchAutofocusDirective,
    CurrencyPipe,
    DatePipe,
    FormsModule,
    ButtonModule,
    CheckboxModule,
    DialogModule,
    FieldsetModule,
    FloatLabelModule,
    InputTextModule,
    ProgressSpinnerModule,
    SelectModule,
    SelectButtonModule,
    ToolbarModule,
    TooltipModule,
    PageFrameComponent,
    ProofEditorComponent,
    ProofOriginalButtonComponent,
    ProofTableComponent,
    ProofViewerComponent,
  ],
  templateUrl: './review-expenses.component.html',
  styleUrl: './review-expenses.component.scss',
})
export class ReviewExpensesComponent implements OnInit {
  readonly store = inject(ReferenceDataStore);
  readonly layout = inject(LayoutService);
  private readonly proofsClient = inject(ExpenseProofsClient);
  private readonly reportsClient = inject(ExpenseReportsClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);

  private readonly current = inject(CurrentOccurrenceStore);
  /** Lifts the current-event filter on this page only (the shell's choice is kept). */
  readonly allEvents = signal(false);
  readonly event = computed(() => (this.allEvents() ? null : this.current.event()));
  readonly occurrence = computed(() => (this.allEvents() ? null : this.current.occurrence()));
  readonly member = signal<UserResponse | null>(null);
  readonly showPaidRejected = signal(false);
  readonly showInternal = signal(false);

  readonly allProofs = signal<ExpenseProofResponse[]>([]);
  readonly loading = signal(false);
  readonly selected = signal<ExpenseProofResponse | null>(null);
  private readonly selectedId = computed(() => this.selected()?.id);
  readonly detailsVisible = signal(false);
  /** The selected proof's details are being edited in the workspace: the decision waits. */
  readonly editingInline = signal(false);
  /** Narrow screens show the proof and the details as tabs. */
  readonly tab = signal<'proof' | 'details'>('proof');
  readonly tabs = [
    { label: 'Justificatif', value: 'proof' },
    { label: 'Détails', value: 'details' },
  ];
  readonly reviewing = signal(false);
  comment = '';

  readonly generating = signal(false);
  readonly reportDialogVisible = signal(false);
  readonly generatedReport = signal<GeneratedExpenseReportResponse | null>(null);

  readonly members = computed(() =>
    [...this.store.users()].sort((a, b) => a.display_name.localeCompare(b.display_name)),
  );
  readonly manualStates = computed(() =>
    this.store.proofStates().filter((state) => state.allow_manual_assignation),
  );

  readonly proofs = computed(() =>
    this.allProofs().filter((proof) => {
      if (this.event() && proof.event_id !== this.event()!.id) return false;
      if (this.occurrence() && proof.occurrence_id !== this.occurrence()!.id) return false;
      if (this.member() && proof.user_id !== this.member()!.id) return false;
      const closed = proof.state.mark_as_paid || !proof.state.valid_for_budget;
      if (closed && !proof.is_internal && !this.showPaidRejected()) return false;
      if (proof.is_internal && !this.showInternal()) return false;
      return true;
    }),
  );

  /** Same rule as the backend: non-internal, not deleted, ready for a report, not yet paid. */
  readonly reportableCount = computed(
    () =>
      this.proofs().filter(
        (proof) =>
          !proof.is_internal &&
          !proof.is_deleted &&
          proof.state.valid_for_report &&
          !proof.state.mark_as_paid,
      ).length,
  );
  readonly reportLabel = computed(() => {
    if (!this.member() || !this.occurrence()) {
      return 'Veuillez sélectionner une occurrence et un membre';
    }
    const count = this.reportableCount();
    return count === 0
      ? 'Aucune dépense disponible pour générer la note de frais'
      : `Générer la note de frais et marquer les ${count} dépenses comme payées (.pdf)...`;
  });

  constructor() {
    // Reset the comment only when moving to another proof, not when the same one is updated
    // (edited or reviewed), so a comment being typed survives an edit.
    effect(() => {
      this.selectedId();
      this.comment = untracked(() => this.selected()?.comment ?? '');
    });
  }

  ngOnInit(): void {
    this.store.load();
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.proofsClient.get_expense_proofs(undefined, undefined).subscribe({
      next: (proofs) => {
        this.allProofs.set(proofs);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }

  showDetails(proof: ExpenseProofResponse): void {
    this.selected.set(proof);
    this.editingInline.set(false);
    this.tab.set('proof');
    this.detailsVisible.set(true);
  }

  /** The table's edit action opens the same workspace, already editing. */
  edit(proof: ExpenseProofResponse): void {
    this.showDetails(proof);
    this.startEdit();
  }

  startEdit(): void {
    this.editingInline.set(true);
    this.tab.set('details');
  }

  /** Closing the workspace drops an edit in progress. */
  onDetailsVisibleChange(visible: boolean): void {
    this.detailsVisible.set(visible);
    if (!visible) this.editingInline.set(false);
  }

  canReview(proof: ExpenseProofResponse | null): boolean {
    return !!proof && !proof.is_locked && !proof.is_internal && !proof.is_deleted;
  }

  severity(color: string): Severity {
    return (color || 'secondary') as Severity;
  }

  select(offset: number): void {
    if (this.editingInline()) return;
    const proofs = this.proofs();
    const index = proofs.findIndex((proof) => proof.id === this.selected()?.id);
    const next = proofs[index + offset];
    if (next) this.selected.set(next);
  }

  setState(state: ProofStateResponse): void {
    const proof = this.selected();
    if (!proof || this.editingInline()) return;
    if (proof.state.id === state.id && proof.comment === this.comment) return;
    if (state.require_comment && !this.comment.trim()) {
      showAlert(
        this.confirmationService,
        'Echec',
        `Un commentaire est requis pour le statut ${state.name}`,
      );
      return;
    }
    this.reviewing.set(true);
    this.proofsClient
      .review_expense_proof(
        proof.id,
        new ReviewExpenseProofRequest({ state_id: state.id, comment: this.comment.trim() }),
      )
      .subscribe({
        next: (updated) => {
          this.reviewing.set(false);
          this.replace(updated);
          this.selected.set(updated);
        },
        error: (error) => {
          this.reviewing.set(false);
          showAlert(this.confirmationService, 'Echec', apiErrorMessage(error));
        },
      });
  }

  onEdited(proof: ExpenseProofResponse): void {
    this.replace(proof);
    // Back to reviewing the corrected proof.
    if (this.selected()?.id === proof.id) this.selected.set(proof);
    this.editingInline.set(false);
  }

  generateReport(): void {
    const member = this.member();
    const occurrence = this.occurrence();
    if (!member || !occurrence) return;
    this.generating.set(true);
    this.generatedReport.set(null);
    this.reportDialogVisible.set(true);
    this.reportsClient
      .generate_expense_report(
        new GenerateExpenseReportRequest({ user_id: member.id, occurrence_id: occurrence.id }),
      )
      .subscribe({
        next: (response) => {
          this.generating.set(false);
          this.generatedReport.set(response);
          this.load();
        },
        error: (error) => {
          this.generating.set(false);
          this.reportDialogVisible.set(false);
          showAlert(this.confirmationService, 'Une erreur est survenue', apiErrorMessage(error));
        },
      });
  }

  openReportPdf(reportId: number): void {
    this.reportsClient.get_expense_report_pdf(reportId).subscribe((file) => openFile(file));
  }

  copy(text: string): void {
    navigator.clipboard
      .writeText(text)
      .then(() => this.messageService.add({ severity: 'success', summary: 'Copié !' }));
  }

  private replace(proof: ExpenseProofResponse): void {
    this.allProofs.update((proofs) => proofs.map((item) => (item.id === proof.id ? proof : item)));
  }
}
