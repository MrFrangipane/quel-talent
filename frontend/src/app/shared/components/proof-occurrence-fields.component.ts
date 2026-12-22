import { Component, computed, inject, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { IftaLabelModule } from 'primeng/iftalabel';
import { SelectModule } from 'primeng/select';

import { ReferenceDataStore } from '../../core/reference-data.store';
import { NoTouchAutofocusDirective } from '../directives/no-touch-autofocus.directive';

/** Event then occurrence of a proof; another event selects its first occurrence. */
@Component({
  selector: 'app-proof-occurrence-fields',
  imports: [NoTouchAutofocusDirective, FormsModule, IftaLabelModule, SelectModule],
  host: { class: 'flex flex-column gap-2' },
  template: `
    <p-iftalabel>
      <p-select
        [inputId]="idPrefix() + '-event'"
        [options]="store.events()"
        optionValue="id"
        [ngModel]="eventId()"
        (ngModelChange)="onEventChange($event)"
        [disabled]="disabled()"
        appendTo="body"
        styleClass="w-full"
      >
        <ng-template #selectedItem let-item>{{ item.emoji }} {{ item.name }}</ng-template>
        <ng-template #item let-item>{{ item.emoji }} {{ item.name }}</ng-template>
      </p-select>
      <label [for]="idPrefix() + '-event'">Evènement</label>
    </p-iftalabel>
    <p-iftalabel>
      <p-select
        [inputId]="idPrefix() + '-occurrence'"
        [options]="occurrences()"
        optionLabel="name"
        optionValue="id"
        [(ngModel)]="occurrenceId"
        [disabled]="disabled()"
        appendTo="body"
        styleClass="w-full"
      />
      <label [for]="idPrefix() + '-occurrence'">Occurrence</label>
    </p-iftalabel>
  `,
})
export class ProofOccurrenceFieldsComponent {
  readonly store = inject(ReferenceDataStore);

  readonly idPrefix = input.required<string>();
  readonly eventId = model.required<number | null>();
  readonly occurrenceId = model.required<number | null>();
  readonly disabled = input(false);
  readonly occurrences = computed(() => this.store.occurrencesOf(this.eventId()));

  onEventChange(eventId: number): void {
    this.eventId.set(eventId);
    this.occurrenceId.set(this.store.occurrencesOf(eventId)[0]?.id ?? null);
  }
}
