import {
  Component,
  computed,
  effect,
  ElementRef,
  inject,
  input,
  output,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { FloatLabelModule } from 'primeng/floatlabel';
import { InputTextModule } from 'primeng/inputtext';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';

import { ExpenseProofResponse, ProofStateResponse } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { fromApiDateTime } from '../../core/utils/dates';
import { buttonSeverity, tagSeverity } from '../../shared/severities';
import { ReviewQueue } from './review-queue';

export interface Decision {
  state: ProofStateResponse;
  comment: string;
}

/** State of the reviewed expense, previous / next, and the decision with its comment. */
@Component({
  selector: 'app-review-decision',
  imports: [
    DatePipe,
    FormsModule,
    ButtonModule,
    FloatLabelModule,
    InputTextModule,
    TagModule,
    TooltipModule,
  ],
  templateUrl: './review-decision.component.html',
  styleUrl: './review-decision.component.scss',
})
export class ReviewDecisionComponent {
  readonly isSandbox = inject(AuthService).organization()?.is_sandbox ?? false;
  readonly queue = inject(ReviewQueue);
  readonly store = inject(ReferenceDataStore);

  readonly proof = input.required<ExpenseProofResponse>();
  /** The details have unsaved changes: they are saved with the decision. */
  readonly dirty = input(false);
  readonly reviewing = input(false);
  /** Moves by that many expenses in the list. */
  readonly move = output<number>();
  readonly decide = output<Decision>();

  comment = '';
  /** A state that requires a comment, clicked while the comment was empty: waits for one. */
  readonly pendingState = signal<ProofStateResponse | null>(null);
  private readonly commentInput = viewChild<ElementRef<HTMLInputElement>>('commentInput');

  readonly manualStates = computed(() =>
    this.store.proofStates().filter((state) => state.allow_manual_assignation),
  );
  private readonly reviewable = computed(() => {
    const proof = this.proof();
    return !proof.is_locked && !proof.is_internal && !proof.is_deleted;
  });
  readonly reviewedAt = computed(() => fromApiDateTime(this.proof().reviewed_at));
  private readonly own = computed(() => this.queue.isMe(this.proof().user_id));
  readonly canReview = computed(() => this.reviewable() && !this.own());
  /** The reviewer's own expense: another accountant has to decide. */
  readonly needsSomeoneElse = computed(() => this.reviewable() && this.own());

  protected readonly buttonSeverity = buttonSeverity;
  protected readonly tagSeverity = tagSeverity;
  private readonly proofId = computed(() => this.proof().id);

  constructor() {
    // Reset the comment only when moving to another proof, not when the same one is updated
    // (edited or reviewed), so a comment being typed survives an edit.
    effect(() => {
      this.proofId();
      this.comment = untracked(() => this.proof().comment);
      this.pendingState.set(null);
    });
  }

  /** A decision button: applies the state, or waits for the comment the state requires. */
  setState(state: ProofStateResponse): void {
    if (this.reviewing()) return;
    const comment = this.comment.trim();
    if (state.require_comment && !comment) {
      this.pendingState.set(state);
      setTimeout(() => this.commentInput()?.nativeElement.focus());
      return;
    }
    this.pendingState.set(null);
    this.decide.emit({ state, comment });
  }

  /** Enter in the comment, or « Confirmer », once the required comment is typed. */
  confirmPending(): void {
    const state = this.pendingState();
    if (state && this.comment.trim()) this.setState(state);
  }
}
