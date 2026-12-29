import { CurrencyPipe } from '@angular/common';
import { Component, computed, inject, input, OnInit, output, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { ProgressSpinnerModule } from 'primeng/progressspinner';

import {
  ExpenseProofResponse,
  ExpenseProofsClient,
  MyMissionsResponse,
  MyTasksResponse,
  Permission,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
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
    ProgressSpinnerModule,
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
  private readonly messageService = inject(MessageService);

  readonly missions = input.required<MyMissionsResponse | null>();
  readonly tasks = input.required<MyTasksResponse | null>();
  /** One of these is still on its way. */
  readonly todoLoading = input(false);
  readonly tick = output<TaskTick>();
  readonly now = new Date();
  readonly nothing = NOTHING;

  readonly canSubmit = computed(() => this.authService.can(Permission.Submit_expenses));
  private readonly proofs = signal<ExpenseProofResponse[]>([]);
  private readonly proofsLoading = signal(false);

  readonly loading = computed(
    () => this.todoLoading() || this.proofsLoading() || !this.store.loaded(),
  );
  readonly latestProofs = computed(() =>
    this.proofs()
      .filter((proof) => !proof.is_deleted)
      .sort((a, b) => b.id - a.id)
      .slice(0, SHOWN_PROOFS),
  );
  readonly items = computed(() =>
    todoItems(this.tasks(), this.missions(), this.store.occurrencesById(), this.now),
  );
  readonly nextItems = computed(() => this.items().slice(0, SHOWN_ITEMS));
  /** What is to be done, then the expenses. The other way round when there is nothing to do. */
  readonly sections = computed(() =>
    this.items().length ? ['todo', 'expenses'] : ['expenses', 'todo'],
  );

  ngOnInit(): void {
    if (!this.canSubmit()) return;
    this.proofsLoading.set(true);
    this.proofsClient.get_my_expense_proofs().subscribe({
      next: (proofs) => {
        this.proofs.set(proofs);
        this.proofsLoading.set(false);
      },
      error: (error) => {
        this.proofsLoading.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }
}
