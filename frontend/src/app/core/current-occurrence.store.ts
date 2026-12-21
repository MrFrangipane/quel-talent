import { computed, effect, inject, Injectable, signal } from '@angular/core';

import { EventResponse, OccurrenceResponse } from './api/api-client';
import { ReferenceDataStore } from './reference-data.store';

const STORAGE_KEY = 'current_occurrence';

interface StoredSelection {
  eventId: number | null;
  occurrenceId: number | null;
}

/**
 * The event occurrence the user is working on, shared by every page that needs one (event
 * dashboard, expense review, proof submission) and shown in the shell's context bar.
 * Kept in localStorage; a link carrying `occurrence_id` replaces it (`selectOccurrenceById`).
 */
@Injectable({ providedIn: 'root' })
export class CurrentOccurrenceStore {
  private readonly referenceData = inject(ReferenceDataStore);

  private readonly eventId = signal<number | null>(null);
  /** Raw id: may be set (from storage or a link) before the reference data is loaded. */
  readonly occurrenceId = signal<number | null>(null);

  readonly occurrence = computed<OccurrenceResponse | null>(() => {
    const id = this.occurrenceId();
    return id === null ? null : (this.referenceData.occurrencesById().get(id) ?? null);
  });
  /** The occurrence's event, or the event picked on its own (no occurrence yet). */
  readonly event = computed<EventResponse | null>(() => {
    const eventId = this.occurrence()?.event_id ?? this.eventId();
    return eventId === null ? null : (this.referenceData.eventsById().get(eventId) ?? null);
  });

  /** Whether the shell's picker dialog is open (pages can open it from an empty state). */
  readonly pickerVisible = signal(false);

  constructor() {
    const stored = this.read();
    this.eventId.set(stored.eventId);
    this.occurrenceId.set(stored.occurrenceId);
    effect(() => {
      const selection: StoredSelection = {
        eventId: this.eventId(),
        occurrenceId: this.occurrenceId(),
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(selection));
    });
  }

  /** Picks an event; its occurrence is preselected when it has only one. */
  selectEvent(event: EventResponse | null): void {
    this.eventId.set(event?.id ?? null);
    const occurrences = this.referenceData.occurrencesOf(event?.id);
    this.occurrenceId.set(occurrences.length === 1 ? occurrences[0].id : null);
  }

  selectOccurrence(occurrence: OccurrenceResponse | null): void {
    if (occurrence) this.eventId.set(occurrence.event_id);
    this.occurrenceId.set(occurrence?.id ?? null);
  }

  /** From a link (`?occurrence_id=`): the event follows once the reference data is loaded. */
  selectOccurrenceById(occurrenceId: number): void {
    this.eventId.set(null);
    this.occurrenceId.set(occurrenceId);
  }

  /** Forgets the selection, e.g. once a legacy import replaced the events it pointed to. */
  clear(): void {
    this.eventId.set(null);
    this.occurrenceId.set(null);
  }

  openPicker(): void {
    this.pickerVisible.set(true);
  }

  private read(): StoredSelection {
    try {
      const value = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null');
      return {
        eventId: typeof value?.eventId === 'number' ? value.eventId : null,
        occurrenceId: typeof value?.occurrenceId === 'number' ? value.occurrenceId : null,
      };
    } catch {
      return { eventId: null, occurrenceId: null };
    }
  }
}
