import { Component, computed, inject, model, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { SelectModule } from 'primeng/select';

import { EventResponse, OccurrenceResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { NoTouchAutofocusDirective } from '../directives/no-touch-autofocus.directive';

/** Event + occurrence pickers, stacked full width (used in the shell's context picker). */
@Component({
  selector: 'app-occurrence-selector',
  imports: [NoTouchAutofocusDirective, FormsModule, SelectModule],
  template: `
    <div class="flex flex-column gap-2">
      <p-select
        [options]="store.events()"
        [ngModel]="event()"
        (ngModelChange)="onEventChange($event)"
        [showClear]="clearable()"
        [filter]="store.events().length > 8"
        filterBy="name"
        placeholder="Evènement"
        appendTo="body"
        styleClass="w-full"
      >
        <ng-template #selectedItem let-item>{{ item.emoji }} {{ item.name }}</ng-template>
        <ng-template #item let-item>{{ item.emoji }} {{ item.name }}</ng-template>
      </p-select>
      <p-select
        [options]="occurrences()"
        [(ngModel)]="occurrence"
        optionLabel="name"
        [showClear]="clearable()"
        [disabled]="!event()"
        placeholder="Occurrence"
        appendTo="body"
        styleClass="w-full"
      />
    </div>
  `,
})
export class OccurrenceSelectorComponent implements OnInit {
  readonly store = inject(ReferenceDataStore);

  readonly event = model<EventResponse | null>(null);
  readonly occurrence = model<OccurrenceResponse | null>(null);
  readonly clearable = model(true);
  readonly occurrences = computed(() => this.store.occurrencesOf(this.event()?.id));

  ngOnInit(): void {
    this.store.load();
  }

  onEventChange(event: EventResponse | null): void {
    this.event.set(event);
    const occurrences = this.store.occurrencesOf(event?.id);
    this.occurrence.set(occurrences.length === 1 ? occurrences[0] : null);
  }
}
