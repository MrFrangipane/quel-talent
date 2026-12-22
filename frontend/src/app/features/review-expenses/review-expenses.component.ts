import { CurrencyPipe, Location } from '@angular/common';
import {
  Component,
  computed,
  DestroyRef,
  effect,
  ElementRef,
  inject,
  OnInit,
  signal,
  TemplateRef,
  untracked,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { FloatLabelModule } from 'primeng/floatlabel';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { SelectModule } from 'primeng/select';
import { SelectButtonModule } from 'primeng/selectbutton';
import { TagModule } from 'primeng/tag';
import { ToastModule } from 'primeng/toast';
import { ToolbarModule } from 'primeng/toolbar';
import { TooltipModule } from 'primeng/tooltip';
import { concatMap, Observable, of, tap } from 'rxjs';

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
import { PageHeaderService } from '../../core/page-header.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { showAlert } from '../../core/utils/alert';
import { apiErrorMessage } from '../../core/utils/api-error';
import { openFile } from '../../core/utils/files';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { ProofEditorComponent } from '../../shared/components/proof-editor.component';
import { ProofOriginalButtonComponent } from '../../shared/components/proof-original-button.component';
import { ProofTableComponent } from '../../shared/components/proof-table.component';
import { ProofViewerComponent } from '../../shared/components/proof-viewer.component';
import { ReportEmailButtonComponent } from '../../shared/components/report-email-button.component';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';

type Severity =
  'success' | 'info' | 'warn' | 'danger' | 'help' | 'primary' | 'secondary' | 'contrast';
type TagSeverity = 'success' | 'info' | 'warn' | 'danger' | 'secondary' | 'contrast';

/** What the undo toast needs to put a decided proof back as it was. */
interface UndoData {
  proofId: number;
  stateId: number;
  comment: string;
}

@Component({
  selector: 'app-review-expenses',
  imports: [
    NoTouchAutofocusDirective,
    CurrencyPipe,
    FormsModule,
    ButtonModule,
    CheckboxModule,
    DialogModule,
    FloatLabelModule,
    InputTextModule,
    MessageModule,
    ProgressSpinnerModule,
    SelectModule,
    SelectButtonModule,
    TagModule,
    ToastModule,
    ToolbarModule,
    TooltipModule,
    PageFrameComponent,
    ProofEditorComponent,
    ProofOriginalButtonComponent,
    ProofTableComponent,
    ProofViewerComponent,
    ReportEmailButtonComponent,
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
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly location = inject(Location);
  /** The reviewed proof lives in the URL (`?proof=12`): deep links, and back closes it on phones. */
  readonly selectedId = signal<number | null>(null);
  readonly selected = computed(() => {
    const id = this.selectedId();
    return id === null ? null : (this.allProofs().find((proof) => proof.id === id) ?? null);
  });
  /** Set once the proof is loaded too (a deep link resolves after the list arrives). */
  private readonly shownId = computed(() => this.selected()?.id);
  /** Where the review replaces the list (narrow screens), it has its own top bar. */
  private readonly header = inject(PageHeaderService);
  private readonly detailBar = viewChild<TemplateRef<unknown>>('detailBar');
  /** The review was opened over the list (narrow screens): closing it goes back in history. */
  private openedByPush = false;
  /** The workspace's details form, always editable: its unsaved changes guard navigation. */
  private readonly editor = viewChild(ProofEditorComponent);
  readonly dirty = computed(() => this.editor()?.dirty() ?? false);
  /** Narrow screens show the proof and the details as tabs. */
  readonly tab = signal<'proof' | 'details'>('proof');
  readonly tabs = computed(() => [
    { label: 'Justificatif', value: 'proof' },
    { label: this.dirty() ? 'Détails •' : 'Détails', value: 'details' },
  ]);
  readonly reviewing = signal(false);
  comment = '';
  /** A state that requires a comment, clicked while the comment was empty: waits for one. */
  readonly pendingState = signal<ProofStateResponse | null>(null);
  private readonly commentInput = viewChild<ElementRef<HTMLInputElement>>('commentInput');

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
      this.shownId();
      this.comment = untracked(() => this.selected()?.comment ?? '');
      this.pendingState.set(null);
    });

    effect(() => {
      const bar = !this.layout.isSplit() && this.selected() ? (this.detailBar() ?? null) : null;
      this.header.bar.set(bar);
    });
    inject(DestroyRef).onDestroy(() => this.header.bar.set(null));

    this.route.queryParamMap
      .pipe(takeUntilDestroyed())
      .subscribe((params) => this.onUrl(params.get('proof')));
  }

  /** The URL changed: our own navigation (already confirmed) or the browser's back / forward. */
  private onUrl(value: string | null): void {
    const id = value ? Number(value) : null;
    if (id === this.selectedId()) return;
    const previous = this.selectedId();
    this.confirmDiscard(
      () => this.selectedId.set(id),
      () => this.navigate(previous, false),
    );
  }

  private navigate(id: number | null, replace: boolean): void {
    this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { proof: id },
      queryParamsHandling: 'merge',
      replaceUrl: replace,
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

  /** A row of the list: opens it in the review panel (beside the list, or in its place). */
  open(proof: ExpenseProofResponse): void {
    if (proof.id === this.selectedId()) {
      this.tab.set('proof');
      return;
    }
    this.confirmDiscard(() => {
      this.tab.set('proof');
      // Over the list (narrow screens), opening adds a history entry so back returns to the list.
      const push = !this.layout.isSplit() && this.selectedId() === null;
      if (push) this.openedByPush = true;
      this.navigate(proof.id, !push);
    });
  }

  /** Back to the list (narrow screens), asking before dropping unsaved changes. */
  close(): void {
    this.confirmDiscard(() => {
      if (this.openedByPush) {
        this.openedByPush = false;
        this.location.back();
      } else {
        this.navigate(null, true);
      }
    });
  }

  /** Moving inside the panel replaces the history entry: back still returns to the list. */
  private moveTo(proof: ExpenseProofResponse): void {
    this.navigate(proof.id, true);
  }

  private confirmDiscard(proceed: () => void, cancel?: () => void): void {
    if (!this.dirty()) {
      proceed();
      return;
    }
    this.confirmationService.confirm({
      header: 'Modifications non enregistrées',
      message: 'Abandonner les modifications de cette dépense ?',
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Abandonner',
      rejectLabel: 'Continuer la modification',
      acceptButtonProps: { severity: 'danger' },
      rejectButtonProps: { severity: 'secondary', outlined: true },
      accept: () => {
        this.editor()?.reset();
        proceed();
      },
      reject: cancel,
    });
  }

  canReview(proof: ExpenseProofResponse | null): boolean {
    return !!proof && !proof.is_locked && !proof.is_internal && !proof.is_deleted;
  }

  severity(color: string): Severity {
    return (color || 'secondary') as Severity;
  }

  /** p-tag knows fewer severities than p-button. */
  tagSeverity(color: string): TagSeverity {
    if (color === 'primary' || color === 'help') return 'info';
    return (color || 'secondary') as TagSeverity;
  }

  /** The list's order as shown (its sort and search), told by the table. Kept while the table is
   * hidden (the panel in its place on narrow screens); before it shows: newest first, its default. */
  private readonly tableOrder = signal<number[] | null>(null);
  readonly listOrder = computed(
    () => this.tableOrder() ?? [...this.proofs()].sort((a, b) => b.id - a.id).map((p) => p.id),
  );

  onTableOrder(proofs: ExpenseProofResponse[]): void {
    this.tableOrder.set(proofs.map((proof) => proof.id));
  }

  /** Neighbour of the selected proof in the list as shown, if any. */
  private neighbour(offset: number): ExpenseProofResponse | null {
    const ids = this.listOrder();
    const index = ids.indexOf(this.selectedId() ?? -1);
    if (index < 0) return null;
    const id = ids[index + offset];
    return id === undefined ? null : (this.allProofs().find((proof) => proof.id === id) ?? null);
  }

  /** « 3 / 12 » in the list as shown. */
  readonly position = computed(() => {
    const ids = this.listOrder();
    const index = ids.indexOf(this.selectedId() ?? -1);
    return index < 0 ? null : { index: index + 1, total: ids.length };
  });

  hasNeighbour(offset: number): boolean {
    return !!this.neighbour(offset);
  }

  select(offset: number): void {
    const next = this.neighbour(offset);
    if (next) this.confirmDiscard(() => this.moveTo(next));
  }

  /** A decision button: applies the state, or waits for the comment the state requires. */
  setState(state: ProofStateResponse): void {
    const proof = this.selected();
    if (!proof || this.reviewing()) return;
    if (state.require_comment && !this.comment.trim()) {
      this.pendingState.set(state);
      setTimeout(() => this.commentInput()?.nativeElement.focus());
      return;
    }
    this.pendingState.set(null);
    if (proof.state.id === state.id && proof.comment === this.comment.trim() && !this.dirty()) {
      this.advance();
      return;
    }
    this.decide(proof, state);
  }

  /** Enter in the comment, or « Confirmer », once the required comment is typed. */
  confirmPending(): void {
    const state = this.pendingState();
    if (state && this.comment.trim()) this.setState(state);
  }

  /** Saves pending corrections first (« valider avec corrections »), then reviews, then moves on. */
  private decide(proof: ExpenseProofResponse, state: ProofStateResponse): void {
    const editor = this.editor();
    const dirty = this.dirty();
    if (dirty && !editor?.valid()) {
      showAlert(
        this.confirmationService,
        'Détails incomplets',
        'Complétez ou annulez les modifications avant de décider.',
      );
      return;
    }
    const before: UndoData = { proofId: proof.id, stateId: proof.state.id, comment: proof.comment };
    const undoable = this.manualStates().some((item) => item.id === proof.state.id);
    // Where to go next is decided before the list changes (the proof may leave the filter).
    const next = this.neighbour(1);

    const save: Observable<unknown> = dirty
      ? this.proofsClient
          .update_expense_proof(proof.id, editor!.updateRequest())
          .pipe(tap((saved) => this.replace(saved)))
      : of(null);

    this.reviewing.set(true);
    save
      .pipe(
        concatMap(() =>
          this.proofsClient.review_expense_proof(
            proof.id,
            new ReviewExpenseProofRequest({ state_id: state.id, comment: this.comment.trim() }),
          ),
        ),
      )
      .subscribe({
        next: (updated) => {
          this.reviewing.set(false);
          this.replace(updated);
          this.messageService.add({
            key: 'review',
            severity: 'success',
            summary: `${state.name}${dirty ? ' (avec corrections)' : ''}`,
            detail: updated.description,
            life: 6000,
            data: undoable ? before : null,
          });
          this.advance(next);
        },
        error: (error) => {
          this.reviewing.set(false);
          showAlert(this.confirmationService, 'Echec', apiErrorMessage(error));
        },
      });
  }

  /** After a decision: the next proof of the queue, or the decided one at the end of it. */
  private advance(next = this.neighbour(1)): void {
    if (next) {
      this.moveTo(next);
    } else {
      this.messageService.add({ severity: 'info', summary: 'Fin de la liste' });
    }
  }

  /** The toast's « Annuler »: puts the state and comment back, and returns to that proof. */
  undo(data: UndoData, messageKey: string): void {
    this.messageService.clear(messageKey);
    this.proofsClient
      .review_expense_proof(
        data.proofId,
        new ReviewExpenseProofRequest({ state_id: data.stateId, comment: data.comment }),
      )
      .subscribe({
        next: (restored) => {
          this.replace(restored);
          this.confirmDiscard(() => this.moveTo(restored));
          this.messageService.add({ severity: 'info', summary: 'Décision annulée' });
        },
        error: (error) => showAlert(this.confirmationService, 'Echec', apiErrorMessage(error)),
      });
  }

  onEdited(proof: ExpenseProofResponse): void {
    this.replace(proof);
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

  onReportEmailed(report: GeneratedExpenseReportResponse): void {
    this.generatedReport.set(new GeneratedExpenseReportResponse({ ...report, email_sent: true }));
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
