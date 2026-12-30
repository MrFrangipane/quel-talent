import { computed, inject, Injectable, signal } from '@angular/core';
import { Router } from '@angular/router';

import { MailTemplatesClient, MailTemplateSummaryResponse } from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { plural } from '../../core/utils/plural';
import { reachable, toContactsRecipientFilter } from '../mailing/contacts/contacts-model';
import { MailSelection, MailSelectionStore } from '../mailing/mail-selection.store';
import { describeAudience, toSelectionFilter } from '../mailing/send/send-model';
import { PeopleFilters } from './people-filters';
import { PeopleSelection } from './people-selection';
import { ActionTargets } from './people-targets';
import { PeopleStore } from './people.store';

/** Writing to people: with which template, and to whom. The email itself is prepared in its own page. */
@Injectable()
export class PeopleEmails {
  private readonly store = inject(PeopleStore);
  private readonly filters = inject(PeopleFilters);
  private readonly selection = inject(PeopleSelection);
  private readonly selectionStore = inject(MailSelectionStore);
  private readonly templatesClient = inject(MailTemplatesClient);
  private readonly messages = inject(Messages);
  private readonly router = inject(Router);

  /** The template emails are written with; none: chosen afterwards. */
  readonly templateId = signal<number | null>(null);
  /** Null until loaded. */
  readonly templates = signal<MailTemplateSummaryResponse[] | null>(null);
  /** None for an unknown id, of a template deleted since. */
  readonly chosenTemplate = computed(() =>
    this.templates()?.find(({ id }) => id === this.templateId()),
  );

  /** Who an email to the list as shown would reach. */
  readonly writable = computed(() => reachable(this.filters.filtered()));
  readonly writeLabel = computed(() => `Écrire à ${plural(this.writable().length, 'personne')}`);
  readonly writeTooltip = computed(() => {
    const left = this.filters.filtered().length - this.writable().length;
    const base = 'Un email aux personnes affichées (cochez-en pour en choisir certaines).';
    if (!left) return base;
    return left > 1
      ? `${base} ${left} personnes exclues (ne viennent pas ou désinscrites).`
      : `${base} 1 personne exclue (ne vient pas ou désinscrite).`;
  });
  private readonly teamNames = computed(
    () => new Map(this.store.teams().map((team) => [team.id, team.name])),
  );

  loadTemplates(): void {
    this.templatesClient.get_mail_templates().subscribe({
      next: (templates) => this.templates.set(templates),
      error: (error) => this.messages.error(error),
    });
  }

  /** Opens a new campaign for exactly these people. */
  emailTo({ contacts, offerable }: ActionTargets): void {
    const keys = contacts.map((contact) => contact.contact_key);
    this.writeTo({
      editionId: this.store.editionId(),
      filter: toSelectionFilter(this.store.editionId(), keys),
      description: plural(keys.length, 'personne choisie', 'personnes choisies'),
      offerableInviteeIds: offerable,
    });
  }

  /**
   * Opens a new campaign for what the list shows. Its filters go with the campaign, so that
   * "send to the new ones" later reaches whoever matches them by then; a search cannot be kept,
   * so the people found are sent to by name.
   */
  emailShown(): void {
    const editionId = this.store.editionId();
    const shown = this.writable();
    if (!shown.length) return;
    const filter =
      toContactsRecipientFilter(editionId, this.filters.current()) ??
      toSelectionFilter(
        editionId,
        shown.map((contact) => contact.contact_key),
      );
    // Offering places is for the waiting list; elsewhere nobody is marked by surprise.
    const offerable =
      this.filters.status() === 'waitlist'
        ? shown.filter((c) => c.invitee_id != null && !c.has_ticket).map((c) => c.invitee_id!)
        : [];
    this.writeTo({
      editionId,
      filter,
      description: describeAudience(filter, this.teamNames()),
      offerableInviteeIds: offerable,
    });
  }

  private writeTo(selection: MailSelection): void {
    this.selectionStore.set(selection, {
      filter: this.filters.current(),
      selected: this.selection.keys(),
    });
    // Not loaded: the next page checks it.
    const template = this.templates() ? this.chosenTemplate()?.id : this.templateId();
    this.router.navigate(['/mailing/new'], { queryParams: { template } });
  }
}
