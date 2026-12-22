import { CurrencyPipe, Location } from '@angular/common';
import {
  Component,
  computed,
  DestroyRef,
  effect,
  inject,
  OnInit,
  signal,
  TemplateRef,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { ToastModule } from 'primeng/toast';

import { ExpenseProofResponse } from '../../core/api/api-client';
import { LayoutService } from '../../core/layout.service';
import { PageHeaderService } from '../../core/page-header.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { showAlert } from '../../core/utils/alert';
import { apiErrorMessage } from '../../core/utils/api-error';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { ProofTableComponent } from '../../shared/components/proof-table.component';
import { ReportGeneratorComponent } from './report-generator.component';
import { Decision } from './review-decision.component';
import { ReviewFiltersComponent } from './review-filters.component';
import { ReviewPanelComponent } from './review-panel.component';
import { ReviewQueue } from './review-queue';

/** What the undo toast needs to put a decided proof back as it was. */
interface UndoData {
  proofId: number;
  stateId: number;
  comment: string;
}

/** Review workspace: the list of expenses and the one under review, kept in the URL. */
@Component({
  selector: 'app-review-expenses',
  imports: [
    CurrencyPipe,
    ButtonModule,
    ProgressSpinnerModule,
    ToastModule,
    PageFrameComponent,
    ProofTableComponent,
    ReportGeneratorComponent,
    ReviewFiltersComponent,
    ReviewPanelComponent,
  ],
  providers: [ReviewQueue],
  templateUrl: './review-expenses.component.html',
  styleUrl: './review-expenses.component.scss',
})
export class ReviewExpensesComponent implements OnInit {
  readonly store = inject(ReferenceDataStore);
  readonly layout = inject(LayoutService);
  readonly queue = inject(ReviewQueue);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly location = inject(Location);
  /** Where the review replaces the list (narrow screens), it has its own top bar. */
  private readonly header = inject(PageHeaderService);
  private readonly detailBar = viewChild<TemplateRef<unknown>>('detailBar');
  /** The review was opened over the list (narrow screens): closing it goes back in history. */
  private openedByPush = false;
  private readonly panel = viewChild(ReviewPanelComponent);
  private readonly dirty = computed(() => this.panel()?.dirty() ?? false);
  readonly tab = signal<'proof' | 'details'>('proof');
  readonly reviewing = signal(false);

  constructor() {
    effect(() => {
      const bar =
        !this.layout.isSplit() && this.queue.selected() ? (this.detailBar() ?? null) : null;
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
    if (id === this.queue.selectedId()) return;
    const previous = this.queue.selectedId();
    this.confirmDiscard(
      () => this.queue.selectedId.set(id),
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
    this.queue.load();
  }

  /** A row of the list: opens it in the review panel (beside the list, or in its place). */
  open(proof: ExpenseProofResponse): void {
    if (proof.id === this.queue.selectedId()) {
      this.tab.set('proof');
      return;
    }
    this.confirmDiscard(() => {
      this.tab.set('proof');
      // Over the list (narrow screens), opening adds a history entry so back returns to the list.
      const push = !this.layout.isSplit() && this.queue.selectedId() === null;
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
        this.panel()?.editor()?.reset();
        proceed();
      },
      reject: cancel,
    });
  }

  move(offset: number): void {
    const next = this.queue.neighbour(offset);
    if (next) this.confirmDiscard(() => this.moveTo(next));
  }

  /** Saves pending corrections first (« valider avec corrections »), then reviews, then moves on. */
  decide(proof: ExpenseProofResponse, { state, comment }: Decision): void {
    const editor = this.panel()?.editor();
    const dirty = this.dirty();
    if (proof.state.id === state.id && proof.comment === comment && !dirty) {
      this.advance();
      return;
    }
    if (dirty && !editor?.valid()) {
      showAlert(
        this.confirmationService,
        'Détails incomplets',
        'Complétez ou annulez les modifications avant de décider.',
      );
      return;
    }
    const before: UndoData = { proofId: proof.id, stateId: proof.state.id, comment: proof.comment };
    const undoable = this.store
      .proofStates()
      .some((item) => item.allow_manual_assignation && item.id === proof.state.id);
    // Where to go next is decided before the list changes (the proof may leave the filter).
    const next = this.queue.neighbour(1);

    this.reviewing.set(true);
    this.queue
      .review(proof.id, { stateId: state.id, comment }, dirty ? editor!.updateRequest() : undefined)
      .subscribe({
        next: (updated) => {
          this.reviewing.set(false);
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
  private advance(next = this.queue.neighbour(1)): void {
    if (next) {
      this.moveTo(next);
    } else {
      this.messageService.add({ severity: 'info', summary: 'Fin de la liste' });
    }
  }

  /** The toast's « Annuler »: puts the state and comment back, and returns to that proof. */
  undo(data: UndoData, messageKey: string): void {
    this.messageService.clear(messageKey);
    this.queue.review(data.proofId, data).subscribe({
      next: (restored) => {
        this.confirmDiscard(() => this.moveTo(restored));
        this.messageService.add({ severity: 'info', summary: 'Décision annulée' });
      },
      error: (error) => showAlert(this.confirmationService, 'Echec', apiErrorMessage(error)),
    });
  }
}
