import { CurrencyPipe } from '@angular/common';
import { Component, computed, inject, input, OnInit, output, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';

import {
  ExpenseProofResponse,
  ExpenseProofsClient,
  MyMissionsResponse,
  MyTasksResponse,
  Permission,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { LoadState } from '../../core/utils/load-state';
import { LoadStateComponent } from '../../shared/components/load-state.component';
import { StateBadgeComponent } from '../../shared/components/state-badge.component';
import { TaskRowComponent } from '../tasks/task-row.component';
import { MyMissionCardComponent } from './my-mission-card.component';
import { TaskTick } from './my-todo.component';
import { NOTHING, todoItems } from './todo';

/** How many are shown: the tabs have the rest. */
const SHOWN_ITEMS = 5;
const SHOWN_PROOFS = 3;

/** « Anything for me? »: a short summary of the other tabs, only about the user. */
@Component({
  selector: 'app-home-overview',
  imports: [
    CurrencyPipe,
    RouterLink,
    ButtonModule,
    LoadStateComponent,
    MyMissionCardComponent,
    StateBadgeComponent,
    TaskRowComponent,
  ],
  templateUrl: './home-overview.component.html',
  styles: `
    .expense {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      padding: 0.5rem 0.75rem;
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-content-border-radius);
      background: var(--p-content-background);
    }

    .expense__what {
      flex: 1;
      min-width: 0;
      overflow-wrap: anywhere;
    }
  `,
})
export class HomeOverviewComponent implements OnInit {
  readonly store = inject(ReferenceDataStore);
  private readonly authService = inject(AuthService);
  private readonly proofsClient = inject(ExpenseProofsClient);

  readonly missions = input.required<MyMissionsResponse | null>();
  readonly tasks = input.required<MyTasksResponse | null>();
  readonly todoStates = input.required<LoadState[]>();
  /** Loads what is to be done again. */
  readonly retry = output<void>();
  readonly tick = output<TaskTick>();
  readonly now = new Date();
  readonly nothing = NOTHING;

  readonly canSubmit = computed(() => this.authService.can(Permission.Submit_expenses));
  private readonly proofs = signal<ExpenseProofResponse[]>([]);
  readonly proofsState = new LoadState();

  readonly states = computed(() => [
    ...this.todoStates(),
    ...(this.canSubmit() ? [this.proofsState] : []),
  ]);
  readonly latestProofs = computed(() =>
    this.proofs()
      .filter((proof) => !proof.is_deleted)
      .sort((a, b) => b.id - a.id)
      .slice(0, SHOWN_PROOFS),
  );
  readonly items = computed(() =>
    todoItems(this.tasks(), this.missions(), this.store.editionsById(), this.now),
  );
  readonly nextItems = computed(() => this.items().slice(0, SHOWN_ITEMS));
  /** What is to be done, then the expenses. The other way round when there is nothing to do. */
  readonly sections = computed(() =>
    this.items().length ? ['todo', 'expenses'] : ['expenses', 'todo'],
  );

  ngOnInit(): void {
    if (this.canSubmit()) this.loadProofs();
  }

  private loadProofs(): void {
    this.proofsState.run(this.proofsClient.get_my_expense_proofs(), (proofs) =>
      this.proofs.set(proofs),
    );
  }

  reload(): void {
    this.retry.emit();
    if (this.canSubmit()) this.loadProofs();
  }
}
