import { computed, inject, Injectable, signal } from '@angular/core';

import { StaffFilter } from '../../core/api/api-client';
import { plural } from '../../core/utils/plural';
import {
  contactCounts,
  ContactFilter,
  EMPTY_CONTACT_FILTER,
  filterContacts,
  NO_TEAM,
  StatusFilter,
} from '../mailing/contacts/contacts-model';
import { headcountLabel, sortByOrder } from './people-model';
import { PeopleStore } from './people.store';
import { LOCALE } from '../../core/utils/locale';

/** What the list of Personnes shows: the filters, what they can be set to, and who is left. */
@Injectable()
export class PeopleFilters {
  private readonly store = inject(PeopleStore);

  readonly status = signal<StatusFilter | null>(null);
  readonly groupFilter = signal<string[]>([]);
  readonly notReceivedSeriesId = signal<number | null>(null);
  readonly search = signal('');
  readonly teamFilter = signal<number[]>([]);
  readonly staffFilter = signal<StaffFilter>(StaffFilter.All);
  readonly optionFilter = signal<string[]>([]);
  /** Tickets bought together shown together. */
  readonly byOrder = signal(false);

  readonly current = computed<ContactFilter>(() => ({
    status: this.status(),
    groups: this.groupFilter(),
    notReceivedSeriesId: this.notReceivedSeriesId(),
    search: this.search(),
    teamIds: this.teamFilter(),
    staff: this.staffFilter(),
    options: this.optionFilter(),
  }));
  readonly filtered = computed(() => filterContacts(this.store.contacts(), this.current()));
  readonly rows = computed(() => (this.byOrder() ? sortByOrder(this.filtered()) : this.filtered()));
  /** How many are in use, for the button they are behind on phones. The search stays in sight. */
  readonly activeCount = computed(
    () =>
      [
        this.status(),
        this.groupFilter().length,
        this.notReceivedSeriesId(),
        this.teamFilter().length,
        this.staffFilter() !== StaffFilter.All,
        this.optionFilter().length,
      ].filter(Boolean).length,
  );

  // ── What they can be set to ───────────────────────────
  readonly totalLabel = computed(() => plural(this.store.contacts().length, 'personne'));
  /** One chip per status (each person is in exactly one), then the unsubscribed; click to filter. */
  readonly countChips = computed(() => {
    const counts = contactCounts(this.store.contacts());
    const chips: {
      value: StatusFilter;
      label: string;
      severity: 'secondary' | 'success' | 'info' | 'warn' | 'danger' | 'contrast';
      always?: boolean;
    }[] = [
      { value: 'ticket', label: `${counts.ticket} avec billet`, severity: 'success', always: true },
      {
        value: 'no_ticket',
        label: `${counts.no_ticket} sans billet`,
        severity: 'info',
        always: true,
      },
      { value: 'waitlist', label: `${counts.waitlist} en attente`, severity: 'contrast' },
      {
        value: 'declined',
        label: `${counts.declined} ne ${counts.declined > 1 ? 'viennent' : 'vient'} pas`,
        severity: 'secondary',
      },
      {
        value: 'uninvited',
        label: plural(counts.uninvited, 'billet non invité', 'billets non invités'),
        severity: 'warn',
      },
      {
        value: 'unsubscribed',
        label: plural(counts.unsubscribed, 'désinscrit'),
        severity: 'danger',
      },
    ];
    if (!this.store.managesInvitees()) return [];
    // A status nobody is in: no chip, unless it is the filter in use.
    return chips
      .filter((chip) => chip.always || counts[chip.value] || this.status() === chip.value)
      .map((chip) => ({ ...chip, ariaLabel: `Afficher : ${chip.label}` }));
  });
  readonly teamChoices = computed(() => {
    const holders = this.store.contacts().filter((contact) => contact.attendee_id);
    if (!this.store.teams().length) return [];
    return [
      ...this.store.teams().map((team) => ({
        value: team.id,
        label: headcountLabel(
          team.name,
          holders.filter((holder) => holder.team_id === team.id),
        ),
      })),
      {
        value: NO_TEAM,
        label: headcountLabel(
          'Sans équipe',
          holders.filter((holder) => !holder.team_id),
        ),
      },
    ];
  });
  readonly hasStaff = computed(() => this.store.contacts().some((contact) => contact.is_staff));
  readonly optionChoices = computed(() =>
    [...new Set(this.store.contacts().flatMap((contact) => contact.options))].sort((a, b) =>
      a.localeCompare(b, LOCALE),
    ),
  );

  toggleStatus(value: StatusFilter): void {
    this.status.set(this.status() === value ? null : value);
  }

  /** As the list was left; or, for another edition, only what makes sense in any of them. */
  restore(left: ContactFilter | undefined): void {
    const filter = left ?? {
      ...EMPTY_CONTACT_FILTER,
      status: this.status(),
      search: this.search(),
    };
    this.status.set(filter.status);
    this.search.set(filter.search);
    this.groupFilter.set(filter.groups);
    this.notReceivedSeriesId.set(filter.notReceivedSeriesId);
    this.teamFilter.set(filter.teamIds);
    this.staffFilter.set(filter.staff);
    this.optionFilter.set(filter.options);
  }
}
