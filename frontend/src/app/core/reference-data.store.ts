import { computed, inject, Injectable, signal } from '@angular/core';
import { forkJoin, Observable, tap } from 'rxjs';

import {
  DepartmentResponse,
  DepartmentsClient,
  EventResponse,
  EventsClient,
  ExpenseTypesClient,
  IncomeTypesClient,
  OccurrenceResponse,
  OccurrencesClient,
  ProofStateResponse,
  ProofStatesClient,
  TypeResponse,
  UserResponse,
  UsersClient,
} from './api/api-client';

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

  readonly events = signal<EventResponse[]>([]);
  readonly occurrences = signal<OccurrenceResponse[]>([]);
  readonly departments = signal<DepartmentResponse[]>([]);
  readonly expenseTypes = signal<TypeResponse[]>([]);
  readonly incomeTypes = signal<TypeResponse[]>([]);
  readonly proofStates = signal<ProofStateResponse[]>([]);
  readonly users = signal<UserResponse[]>([]);
  readonly loaded = signal(false);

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
  readonly usersById = computed(() => new Map(this.users().map((item) => [item.id, item])));

  /** Loads once; later calls are no-ops. */
  load(): void {
    if (!this.loaded()) this.refresh().subscribe();
  }

  refresh(): Observable<unknown> {
    return forkJoin({
      events: this.eventsClient.get_events(),
      occurrences: this.occurrencesClient.get_occurrences(undefined, false),
      departments: this.departmentsClient.get_departments(),
      expenseTypes: this.expenseTypesClient.get_expense_types(),
      incomeTypes: this.incomeTypesClient.get_income_types(),
      proofStates: this.proofStatesClient.get_proof_states(false),
      users: this.usersClient.get_users(),
    }).pipe(
      tap((data) => {
        this.events.set(data.events);
        this.occurrences.set(data.occurrences);
        this.departments.set(data.departments);
        this.expenseTypes.set(data.expenseTypes);
        this.incomeTypes.set(data.incomeTypes);
        this.proofStates.set(data.proofStates);
        this.users.set(data.users);
        this.loaded.set(true);
      }),
    );
  }

  /** Replace (or add) one occurrence after a page changed it. */
  upsertOccurrence(occurrence: OccurrenceResponse): void {
    this.occurrences.update((items) =>
      items.some((item) => item.id === occurrence.id)
        ? items.map((item) => (item.id === occurrence.id ? occurrence : item))
        : [...items, occurrence],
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
    return this.usersById().get(userId)?.display_name ?? '';
  }
}
