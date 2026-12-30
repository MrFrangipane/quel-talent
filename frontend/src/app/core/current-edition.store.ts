import { computed, effect, inject, Injectable, signal } from '@angular/core';

import { EventResponse, EditionResponse } from './api/api-client';
import { ORGANIZATION_SLUG } from './organization/organization-path';
import { ReferenceDataStore } from './reference-data.store';

/** Each organization has its own editions. */
const STORAGE_KEY = currentEditionKey(ORGANIZATION_SLUG);

export function currentEditionKey(slug: string | null): string {
  return `current_edition:${slug}`;
}

interface StoredSelection {
  eventId: number | null;
  editionId: number | null;
}

/**
 * The event edition the user is working on, shared by every page that needs one (event
 * dashboard, expense review, proof submission) and shown in the shell's context bar.
 * Kept in localStorage; a link carrying `edition_id` replaces it (`selectEditionById`).
 */
@Injectable({ providedIn: 'root' })
export class CurrentEditionStore {
  private readonly referenceData = inject(ReferenceDataStore);

  private readonly eventId = signal<number | null>(null);
  /** Raw id: may be set (from storage or a link) before the reference data is loaded. */
  readonly editionId = signal<number | null>(null);

  readonly edition = computed<EditionResponse | null>(() => {
    const id = this.editionId();
    return id === null ? null : (this.referenceData.editionsById().get(id) ?? null);
  });
  /** The edition's event, or the event picked on its own (no edition yet). */
  readonly event = computed<EventResponse | null>(() => {
    const eventId = this.edition()?.event_id ?? this.eventId();
    return eventId === null ? null : (this.referenceData.eventsById().get(eventId) ?? null);
  });

  /** Whether the shell's picker dialog is open (pages can open it from an empty state). */
  readonly pickerVisible = signal(false);

  constructor() {
    const stored = this.read();
    this.eventId.set(stored.eventId);
    this.editionId.set(stored.editionId);
    effect(() => {
      const selection: StoredSelection = {
        eventId: this.eventId(),
        editionId: this.editionId(),
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(selection));
    });
  }

  /** Picks an event; its edition is preselected when it has only one. */
  selectEvent(event: EventResponse | null): void {
    this.eventId.set(event?.id ?? null);
    const editions = this.referenceData.editionsOf(event?.id);
    this.editionId.set(editions.length === 1 ? editions[0].id : null);
  }

  selectEdition(edition: EditionResponse | null): void {
    if (edition) this.eventId.set(edition.event_id);
    this.editionId.set(edition?.id ?? null);
  }

  /** From a link (`?edition_id=`): the event follows once the reference data is loaded. */
  selectEditionById(editionId: number): void {
    this.eventId.set(null);
    this.editionId.set(editionId);
  }

  openPicker(): void {
    this.pickerVisible.set(true);
  }

  private read(): StoredSelection {
    try {
      const value = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null');
      return {
        eventId: typeof value?.eventId === 'number' ? value.eventId : null,
        editionId: typeof value?.editionId === 'number' ? value.editionId : null,
      };
    } catch {
      return { eventId: null, editionId: null };
    }
  }
}
