import { computed, inject, Injectable, signal } from '@angular/core';
import { MessageService } from 'primeng/api';
import { concatMap, Observable, of, tap } from 'rxjs';

import {
  ExpenseProofResponse,
  ExpenseProofsClient,
  ReviewExpenseProofRequest,
  UpdateExpenseProofRequest,
  UserResponse,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { CurrentOccurrenceStore } from '../../core/current-occurrence.store';
import { apiErrorMessage } from '../../core/utils/api-error';

/** The expenses to review: loading, filters, the reviewed one and its neighbours. */
@Injectable()
export class ReviewQueue {
  private readonly proofsClient = inject(ExpenseProofsClient);
  private readonly messageService = inject(MessageService);
  private readonly current = inject(CurrentOccurrenceStore);
  private readonly auth = inject(AuthService);

  /** Lifts the current-event filter on this page only (the shell's choice is kept). */
  readonly allEvents = signal(false);
  readonly event = computed(() => (this.allEvents() ? null : this.current.event()));
  readonly occurrence = computed(() => (this.allEvents() ? null : this.current.occurrence()));
  readonly member = signal<UserResponse | null>(null);
  readonly showPaidRejected = signal(false);
  readonly showInternal = signal(false);

  readonly allProofs = signal<ExpenseProofResponse[]>([]);
  readonly loading = signal(false);
  /** The reviewed proof lives in the URL (`?proof=12`): deep links, and back closes it on phones. */
  readonly selectedId = signal<number | null>(null);
  readonly selected = computed(() => {
    const id = this.selectedId();
    return id === null ? null : (this.allProofs().find((proof) => proof.id === id) ?? null);
  });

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

  /** Same rule as the backend: nobody reviews or reimburses their own expenses, admins included. */
  isMe(userId: string | undefined): boolean {
    return !!userId && userId === this.auth.currentUser()?.id;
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

  /** Applies a decision, saving the corrections made to the details first, if any. */
  review(
    proofId: number,
    decision: { stateId: number; comment: string },
    corrections?: UpdateExpenseProofRequest,
  ): Observable<ExpenseProofResponse> {
    const save: Observable<unknown> = corrections
      ? this.proofsClient
          .update_expense_proof(proofId, corrections)
          .pipe(tap((saved) => this.replace(saved)))
      : of(null);
    return save.pipe(
      concatMap(() =>
        this.proofsClient.review_expense_proof(
          proofId,
          new ReviewExpenseProofRequest({ state_id: decision.stateId, comment: decision.comment }),
        ),
      ),
      tap((updated) => this.replace(updated)),
    );
  }

  /** The server's version of a proof, after an edit or a decision. */
  replace(proof: ExpenseProofResponse): void {
    this.allProofs.update((proofs) => proofs.map((item) => (item.id === proof.id ? proof : item)));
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
  neighbour(offset: number): ExpenseProofResponse | null {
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
}
