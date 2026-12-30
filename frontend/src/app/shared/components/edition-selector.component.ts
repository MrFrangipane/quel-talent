import { Component, computed, inject, model, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { SelectModule } from 'primeng/select';

import { EventResponse, EditionResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { NoTouchAutofocusDirective } from '../directives/no-touch-autofocus.directive';
import { LoadStateComponent } from './load-state.component';

/** Event + edition pickers, stacked full width (used in the shell's context picker). */
@Component({
  selector: 'app-edition-selector',
  imports: [NoTouchAutofocusDirective, FormsModule, LoadStateComponent, SelectModule],
  template: `
    <app-load-state
      class="flex flex-column gap-2"
      [state]="store.state"
      shape="text"
      (retry)="store.refresh()"
    >
      <ng-template>
        <p-select
          [options]="store.events()"
          [ngModel]="event()"
          (ngModelChange)="onEventChange($event)"
          [showClear]="clearable()"
          [filter]="store.events().length > 8"
          filterBy="name"
          placeholder="Évènement"
          appendTo="body"
          styleClass="w-full"
        >
          <ng-template #selectedItem let-item>{{ item.emoji }} {{ item.name }}</ng-template>
          <ng-template #item let-item>{{ item.emoji }} {{ item.name }}</ng-template>
        </p-select>
        <p-select
          [options]="editions()"
          [(ngModel)]="edition"
          optionLabel="name"
          [showClear]="clearable()"
          [disabled]="!event()"
          placeholder="Édition"
          appendTo="body"
          styleClass="w-full"
        />
      </ng-template>
    </app-load-state>
  `,
})
export class EditionSelectorComponent implements OnInit {
  readonly store = inject(ReferenceDataStore);

  readonly event = model<EventResponse | null>(null);
  readonly edition = model<EditionResponse | null>(null);
  readonly clearable = model(true);
  readonly editions = computed(() => this.store.editionsOf(this.event()?.id));

  ngOnInit(): void {
    this.store.load();
  }

  onEventChange(event: EventResponse | null): void {
    this.event.set(event);
    const editions = this.store.editionsOf(event?.id);
    this.edition.set(editions.length === 1 ? editions[0] : null);
  }
}
