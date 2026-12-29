import { Component, computed, inject, input, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { ProgressSpinnerModule } from 'primeng/progressspinner';

import { MyMissionsResponse, Permission, PlanningClient } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { MyExpensesComponent } from '../my-expenses/my-expenses.component';
import { HomeOverviewComponent } from './home-overview.component';
import { MyMissionsComponent } from './my-missions.component';

interface HomeTab {
  id: 'overview' | 'missions' | 'expenses';
  name: string;
  icon: string;
}

/**
 * What concerns the user, in every edition. Laid out like « Gérer un évènement », with one
 * difference: on phones all the tabs fit without scrolling, so keep them few and their names short.
 */
@Component({
  selector: 'app-home',
  imports: [
    RouterLink,
    ButtonModule,
    ProgressSpinnerModule,
    PageFrameComponent,
    HomeOverviewComponent,
    MyExpensesComponent,
    MyMissionsComponent,
  ],
  templateUrl: './home.component.html',
  styleUrl: './home.component.scss',
})
export class HomeComponent implements OnInit {
  private readonly authService = inject(AuthService);
  private readonly client = inject(PlanningClient);
  private readonly messageService = inject(MessageService);
  readonly store = inject(ReferenceDataStore);

  /** Query parameter. */
  readonly tab = input<string>();

  readonly missions = signal<MyMissionsResponse | null>(null);
  readonly missionsLoading = signal(false);

  readonly tabs = computed<HomeTab[]>(() => {
    const sections: HomeTab[] = [];
    if (this.authService.can(Permission.Read_events)) {
      sections.push({ id: 'missions', name: 'Missions', icon: 'pi pi-calendar-clock' });
    }
    if (this.authService.can(Permission.Submit_expenses)) {
      sections.push({ id: 'expenses', name: 'Dépenses', icon: 'pi pi-euro' });
    }
    // A summary of a single section would only be in the way.
    if (sections.length < 2) return sections;
    return [{ id: 'overview', name: 'Aperçu', icon: 'pi pi-home' }, ...sections];
  });
  readonly tabId = computed(
    () => (this.tabs().find((item) => item.id === this.tab()) ?? this.tabs()[0])?.id,
  );

  ngOnInit(): void {
    this.store.load();
    if (!this.authService.can(Permission.Read_events)) return;
    this.missionsLoading.set(true);
    this.client.get_my_missions().subscribe({
      next: (missions) => {
        this.missions.set(missions);
        this.missionsLoading.set(false);
      },
      error: (error) => {
        this.missionsLoading.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }
}
