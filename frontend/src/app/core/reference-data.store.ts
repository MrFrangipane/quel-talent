import { computed, inject, Injectable, signal } from '@angular/core';
import { forkJoin, of } from 'rxjs';

import {
  DepartmentResponse,
  DepartmentsClient,
  EventResponse,
  EventsClient,
  ExpenseTypesClient,
  IncomeTypesClient,
  EditionResponse,
  EditionsClient,
  Permission,
  ProofStateResponse,
  ProofStatesClient,
  TypeResponse,
  UserNameResponse,
  UserResponse,
  UsersClient,
} from './api/api-client';
import { AuthService } from './auth/auth.service';
import { LoadState } from './utils/load-state';

/**
 * Small cache of the reference data used by most pages (events, editions, departments, types,
 * states, users). Pages call `load()` on init and `refresh()` after they change one of these.
 */
@Injectable({ providedIn: 'root' })
export class ReferenceDataStore {
  private readonly eventsClient = inject(EventsClient);
  private readonly editionsClient = inject(EditionsClient);
  private readonly departmentsClient = inject(DepartmentsClient);
  private readonly expenseTypesClient = inject(ExpenseTypesClient);
  private readonly incomeTypesClient = inject(IncomeTypesClient);
  private readonly proofStatesClient = inject(ProofStatesClient);
  private readonly usersClient = inject(UsersClient);
  private readonly authService = inject(AuthService);

  readonly events = signal<EventResponse[]>([]);
  readonly editions = signal<EditionResponse[]>([]);
  readonly departments = signal<DepartmentResponse[]>([]);
  readonly expenseTypes = signal<TypeResponse[]>([]);
  readonly incomeTypes = signal<TypeResponse[]>([]);
  readonly proofStates = signal<ProofStateResponse[]>([]);
  /** With their emails and roles: empty for those who may not read them. */
  readonly users = signal<UserResponse[]>([]);
  readonly userNames = signal<UserNameResponse[]>([]);
  /** For the pages that cannot be read without it. */
  readonly state = new LoadState();
  /** What is loaded depends on the user: someone else logging in gets their own. */
  private requestedFor: string | undefined;

  readonly eventsById = computed(() => new Map(this.events().map((item) => [item.id, item])));
  readonly editionsById = computed(() => new Map(this.editions().map((item) => [item.id, item])));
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

  /** Loads once per user; later calls are no-ops, unless it failed. */
  load(): void {
    const isRequested = this.state.loading() || this.state.loaded();
    if (isRequested && this.requestedFor === this.authService.currentUser()?.id) return;
    this.state.reset();
    this.refresh();
  }

  refresh(): void {
    this.requestedFor = this.authService.currentUser()?.id;
    const request = forkJoin({
      events: this.eventsClient.get_events(),
      editions: this.editionsClient.get_editions(undefined, false),
      departments: this.departmentsClient.get_departments(),
      expenseTypes: this.expenseTypesClient.get_expense_types(),
      incomeTypes: this.incomeTypesClient.get_income_types(),
      proofStates: this.proofStatesClient.get_proof_states(false),
      userNames: this.usersClient.get_user_names(),
      users: this.authService.can(Permission.Read_users) ? this.usersClient.get_users() : of([]),
    });
    this.state.run(request, (data) => {
      this.events.set(data.events);
      this.editions.set(data.editions);
      this.departments.set(data.departments);
      this.expenseTypes.set(data.expenseTypes);
      this.incomeTypes.set(data.incomeTypes);
      this.proofStates.set(data.proofStates);
      this.userNames.set(data.userNames);
      this.users.set(data.users);
    });
  }

  /** Replace (or add) one edition after a page changed it. Same order as the API: latest first. */
  upsertEdition(edition: EditionResponse): void {
    this.editions.update((items) =>
      [...items.filter((item) => item.id !== edition.id), edition].sort(
        (a, b) => b.date.localeCompare(a.date) || b.id - a.id,
      ),
    );
  }

  editionsOf(eventId: number | null | undefined): EditionResponse[] {
    return eventId == null ? [] : this.editions().filter((item) => item.event_id === eventId);
  }

  editionLabel(editionId: number): string {
    const edition = this.editionsById().get(editionId);
    if (!edition) return '';
    const event = this.eventsById().get(edition.event_id);
    return `${event ? `${event.emoji} ${event.name} - ` : ''}${edition.name}`;
  }

  userName(userId: string | null | undefined): string {
    if (!userId) return '';
    return this.namesById().get(userId) ?? '';
  }
}
