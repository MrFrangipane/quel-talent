import { CurrencyPipe, NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, input, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { ProgressSpinnerModule } from 'primeng/progressspinner';

import {
  ExpenseProofResponse,
  ExpenseProofsClient,
  MyMissionsResponse,
  Permission,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { StateBadgeComponent } from '../../shared/components/state-badge.component';
import { MyMissionCardComponent } from './my-mission-card.component';
import { upcomingMissions } from './my-missions';

/** How many of each are shown: the tabs have the rest. */
const SHOWN = 3;

/** « Anything for me? »: a short summary of the other tabs, only about the user. */
@Component({
  selector: 'app-home-overview',
  imports: [
    CurrencyPipe,
    NgTemplateOutlet,
    RouterLink,
    ButtonModule,
    ProgressSpinnerModule,
    MyMissionCardComponent,
    StateBadgeComponent,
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

  readonly mine = input.required<MyMissionsResponse | null>();
  /** `mine` is still on its way. */
  readonly missionsLoading = input(false);

  readonly canSubmit = computed(() => this.authService.can(Permission.Submit_expenses));
  private readonly proofs = signal<ExpenseProofResponse[]>([]);
  private readonly proofsLoading = signal(false);

  readonly loading = computed(
    () => this.missionsLoading() || this.proofsLoading() || !this.store.loaded(),
  );
  readonly latestProofs = computed(() =>
    this.proofs()
      .filter((proof) => !proof.is_deleted)
      .sort((a, b) => b.id - a.id)
      .slice(0, SHOWN),
  );
  readonly nextMissions = computed(() =>
    upcomingMissions(this.mine()?.missions ?? [], this.store.occurrencesById(), new Date()).slice(
      0,
      SHOWN,
    ),
  );
  /** Without anything to do, the expenses matter more. */
  readonly missionsFirst = computed(() => this.nextMissions().length > 0);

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
