import { computed, inject, Injectable, signal } from '@angular/core';

import { ContactState, MailContactResponse } from '../../core/api/api-client';
import { PeopleFilters } from './people-filters';
import { targetsOf } from './people-targets';
import { PeopleStore } from './people.store';

const NOBODY: ReadonlySet<string> = new Set();

/** The people ticked in Personnes, to act on together. Kept from one search to the next. */
@Injectable()
export class PeopleSelection {
  private readonly store = inject(PeopleStore);
  private readonly filters = inject(PeopleFilters);

  private readonly ticked = signal(NOBODY);
  readonly contacts = computed(() => {
    const ticked = this.ticked();
    return this.store.contacts().filter((contact) => ticked.has(contact.contact_key));
  });
  /** Their contact keys. Whoever left the list meanwhile is no longer selected. */
  readonly keys = computed<ReadonlySet<string>>(
    () => new Set(this.contacts().map((contact) => contact.contact_key)),
  );
  readonly count = computed(() => this.keys().size);
  /** What each action would apply to among them. */
  readonly targets = computed(() => targetsOf(this.contacts(), this.store.invitedEmails()));
  readonly allSelected = computed(() => {
    const rows = this.filters.filtered();
    return rows.length > 0 && rows.every((contact) => this.has(contact));
  });
  /** People ticked that the filters no longer show: the selection is kept from one search to the next. */
  readonly hiddenSelected = computed(() => {
    const shown = this.filters.filtered().filter((contact) => this.has(contact));
    return this.count() - shown.length;
  });
  /** On the waiting list and not offered a place yet, in order. */
  readonly firstWaiting = computed(() =>
    this.filters.filtered().filter((contact) => contact.state === ContactState.Waitlisted),
  );
  readonly firstCount = signal(1);

  has(contact: MailContactResponse): boolean {
    return this.keys().has(contact.contact_key);
  }

  restore(keys: ReadonlySet<string> | undefined): void {
    this.ticked.set(keys ?? NOBODY);
  }

  clear(): void {
    this.ticked.set(NOBODY);
  }

  toggle(contact: MailContactResponse, checked: boolean): void {
    this.setSelected([contact], checked);
  }

  /** Every row the filters show, on all pages (not only the one on screen). */
  selectAll(checked: boolean): void {
    this.setSelected(this.filters.filtered(), checked);
  }

  private setSelected(contacts: MailContactResponse[], checked: boolean): void {
    const next = new Set(this.keys());
    for (const contact of contacts) {
      if (checked) next.add(contact.contact_key);
      else next.delete(contact.contact_key);
    }
    this.ticked.set(next);
  }

  /** The next people in line, to offer them a place. */
  selectFirst(): void {
    const keys = this.firstWaiting()
      .slice(0, this.firstCount())
      .map((contact) => contact.contact_key);
    this.ticked.set(new Set(keys));
  }

  private shownOfOrder(orderId: number): MailContactResponse[] {
    return this.filters.filtered().filter((contact) => contact.order_id === orderId);
  }

  orderSelected(orderId: number): boolean {
    return this.shownOfOrder(orderId).every((contact) => this.has(contact));
  }

  toggleOrder(orderId: number, checked: boolean): void {
    this.setSelected(this.shownOfOrder(orderId), checked);
  }
}
