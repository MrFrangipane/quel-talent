import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';

import { MailContactResponse } from '../../core/api/api-client';
import { LayoutService } from '../../core/layout.service';
import { plural } from '../../core/utils/plural';
import { CONTACT_STATUS, receivedSummary, statusLabel } from '../mailing/contacts/contacts-model';
import { PeopleActions } from './people-actions';
import { PeopleFilters } from './people-filters';
import { PeopleSelection } from './people-selection';
import { PeopleTeams } from './people-teams';
import { PeopleStore } from './people.store';

const PAGE_SIZE = 50;

/** One row per person; a click on the name opens their details and actions. */
@Component({
  selector: 'app-people-table',
  imports: [
    NgTemplateOutlet,
    FormsModule,
    ButtonModule,
    CheckboxModule,
    SelectModule,
    TableModule,
    TagModule,
    TooltipModule,
  ],
  host: { class: 'block' },
  templateUrl: './people-table.component.html',
  styles: `
    .team-dot {
      display: inline-block;
      width: 0.75rem;
      height: 0.75rem;
      margin-right: 0.5rem;
      border-radius: 50%;
      vertical-align: middle;
    }
    .person {
      padding: 0;
      font: inherit;
      text-align: left;
      color: inherit;
      cursor: pointer;
      background: none;
      border: 0;
    }
    .person:focus-visible {
      outline: 2px solid var(--p-primary-color);
    }
    .order-row td {
      background: var(--p-content-hover-background);
      font-weight: 600;
    }
  `,
})
export class PeopleTableComponent {
  readonly store = inject(PeopleStore);
  readonly filters = inject(PeopleFilters);
  readonly selection = inject(PeopleSelection);
  readonly teams = inject(PeopleTeams);
  readonly actions = inject(PeopleActions);
  readonly phone = inject(LayoutService).isMobile;

  readonly plural = plural;
  readonly pageSize = PAGE_SIZE;
  /** The person whose details and actions are open. */
  readonly openKey = model<string | null>(null);

  readonly showPosition = computed(() => this.filters.status() === 'waitlist');
  readonly columnCount = computed(() => {
    const always = 2 + (this.showPosition() ? 1 : 0);
    if (this.phone()) return always;
    return (
      always + 2 + (this.store.managesInvitees() ? 1 : 0) + (this.store.series().length ? 1 : 0)
    );
  });
  readonly receivedHeaderTooltip = computed(
    () =>
      `Envois reçus : ${this.store
        .series()
        .map((s) => s.template_name)
        .join(' · ')}`,
  );

  statusSeverity(contact: MailContactResponse) {
    return CONTACT_STATUS[contact.state].severity;
  }

  statusText(contact: MailContactResponse): string {
    return statusLabel(contact);
  }

  receivedOf(contact: MailContactResponse) {
    return receivedSummary(contact, this.store.series());
  }

  /** Under the name: their email, or who bought their ticket. */
  origin(contact: MailContactResponse): string {
    const buyer = contact.invitee_id ? undefined : this.store.inviteeByEmail().get(contact.email);
    if (buyer) return `Billet pris par ${buyer.full_name || buyer.email}`;
    return contact.full_name ? contact.email : '';
  }

  /** A buyer of several tickets who is none of the holders, as far as is known. */
  unsureTicket(contact: MailContactResponse): string | null {
    if (!contact.invitee_id || !contact.has_ticket || contact.attendee_id) return null;
    return this.store.toCheckIds().has(contact.invitee_id)
      ? 'son billet : à préciser'
      : "billets pris pour d'autres";
  }

  details(contact: MailContactResponse): string {
    const parts = contact.attendee_id
      ? [
          `Commande ${contact.order_id}`,
          contact.options.length ? `Options : ${contact.options.join(', ')}` : 'Aucune option',
        ]
      : ['Pas de billet à son nom'];
    const buyer = this.store.inviteeByEmail().get(contact.ticket_email);
    if (contact.invitee_id && contact.attendee_id && buyer !== contact) {
      parts.push(`Billet pris par ${buyer?.full_name || contact.ticket_email}`);
    }
    if (contact.invitee_id) parts.unshift(`Groupe : ${contact.group || 'aucun'}`);
    if (this.store.series().length) parts.push(`Emails : ${this.receivedOf(contact).tooltip}`);
    return parts.join(' · ');
  }

  // ── Tickets bought together ───────────────────────────
  startsOrder(contact: MailContactResponse, rowIndex: number): boolean {
    // Said again at the top of a page.
    if (rowIndex % PAGE_SIZE === 0) return true;
    return this.filters.rows()[rowIndex - 1]?.order_id !== contact.order_id;
  }

  orderTitle(orderId: number | undefined): string {
    if (!orderId) return 'Sans billet à leur nom';
    const holders = this.store.contacts().filter((contact) => contact.order_id === orderId);
    const [first] = holders;
    // The buyer is known by email only: their name comes from the invite list, or from a lone ticket.
    const buyer =
      this.store.inviteeByEmail().get(first.ticket_email)?.full_name ||
      (holders.length === 1 ? first.full_name : first.ticket_email);
    return `Commande ${orderId} · ${buyer} · ${plural(holders.length, 'billet')}`;
  }
}
