import { computed, inject, Injectable, signal } from '@angular/core';
import { forkJoin, Observable, of, tap } from 'rxjs';

import {
  DepartmentResponse,
  DepartmentsClient,
  EventResponse,
  EventsClient,
  ExpenseTypesClient,
  IncomeTypesClient,
  OccurrenceResponse,
  OccurrencesClient,
  Permission,
  ProofStateResponse,
  ProofStatesClient,
  TypeResponse,
  UserNameResponse,
  UserResponse,
  UsersClient,
} from './api/api-client';
import { AuthService } from './auth/auth.service';

/**
 * Small cache of the reference data used by most pages (events, occurrences, departments, types,
 * states, users). Pages call `load()` on init and `refresh()` after they change one of these.
 */
@Injectable({ providedIn: 'root' })
export class ReferenceDataStore {
  private readonly eventsClient = inject(EventsClient);
  private readonly occurrencesClient = inject(OccurrencesClient);
  private readonly departmentsClient = inject(DepartmentsClient);
  private readonly expenseTypesClient = inject(ExpenseTypesClient);
  private readonly incomeTypesClient = inject(IncomeTypesClient);
  private readonly proofStatesClient = inject(ProofStatesClient);
  private readonly usersClient = inject(UsersClient);
  private readonly authService = inject(AuthService);

  readonly events = signal<EventResponse[]>([]);
  readonly occurrences = signal<OccurrenceResponse[]>([]);
  readonly departments = signal<DepartmentResponse[]>([]);
  readonly expenseTypes = signal<TypeResponse[]>([]);
  readonly incomeTypes = signal<TypeResponse[]>([]);
  readonly proofStates = signal<ProofStateResponse[]>([]);
  /** With their emails and roles: empty for those who may not read them. */
  readonly users = signal<UserResponse[]>([]);
  readonly userNames = signal<UserNameResponse[]>([]);
  readonly loaded = signal(false);
  /** What is loaded depends on the user: someone else logging in gets their own. */
  private loadedFor: string | undefined;

  readonly eventsById = computed(() => new Map(this.events().map((item) => [item.id, item])));
  readonly occurrencesById = computed(
    () => new Map(this.occurrences().map((item) => [item.id, item])),
  );
  readonly departmentsById = computed(
    () => new Map(this.departments().map((item) => [item.id, item])),
  );
  readonly expenseTypesById = computed(
    () => new Map(this.expenseTypes().map((item) => [item.id, item])),
  );
  readonly incomeTypesById = computed(
    () => new Map(this.incomeTypes().map((item) => [item.id, item])),
  );
  /** Everyone's name; by email those without one, for whoever may see it. */
  private readonly namesById = computed(
    () =>
      new Map([
        ...this.userNames().map((item): [string, string] => [item.id, item.full_name]),
        ...this.users().map((item): [string, string] => [item.id, item.display_name]),
      ]),
  );

  /** Loads once per user; later calls are no-ops. */
  load(): void {
    if (!this.loaded() || this.loadedFor !== this.authService.currentUser()?.id)
      this.refresh().subscribe();
  }

  refresh(): Observable<unknown> {
    const userId = this.authService.currentUser()?.id;
    return forkJoin({
      events: this.eventsClient.get_events(),
      occurrences: this.occurrencesClient.get_occurrences(undefined, false),
      departments: this.departmentsClient.get_departments(),
      expenseTypes: this.expenseTypesClient.get_expense_types(),
      incomeTypes: this.incomeTypesClient.get_income_types(),
      proofStates: this.proofStatesClient.get_proof_states(false),
      userNames: this.usersClient.get_user_names(),
      users: this.authService.can(Permission.Read_users) ? this.usersClient.get_users() : of([]),
    }).pipe(
      tap((data) => {
        this.events.set(data.events);
        this.occurrences.set(data.occurrences);
        this.departments.set(data.departments);
        this.expenseTypes.set(data.expenseTypes);
        this.incomeTypes.set(data.incomeTypes);
        this.proofStates.set(data.proofStates);
        this.userNames.set(data.userNames);
        this.users.set(data.users);
        this.loadedFor = userId;
        this.loaded.set(true);
      }),
    );
  }

  /** Replace (or add) one occurrence after a page changed it. Same order as the API: latest first. */
  upsertOccurrence(occurrence: OccurrenceResponse): void {
    this.occurrences.update((items) =>
      [...items.filter((item) => item.id !== occurrence.id), occurrence].sort(
        (a, b) => b.date.localeCompare(a.date) || b.id - a.id,
      ),
    );
  }

  occurrencesOf(eventId: number | null | undefined): OccurrenceResponse[] {
    return eventId == null ? [] : this.occurrences().filter((item) => item.event_id === eventId);
  }

  occurrenceLabel(occurrenceId: number): string {
    const occurrence = this.occurrencesById().get(occurrenceId);
    if (!occurrence) return '';
    const event = this.eventsById().get(occurrence.event_id);
    return `${event ? `${event.emoji} ${event.name} - ` : ''}${occurrence.name}`;
  }

  userName(userId: string | null | undefined): string {
    if (!userId) return '';
    return this.namesById().get(userId) ?? '';
  }
}
