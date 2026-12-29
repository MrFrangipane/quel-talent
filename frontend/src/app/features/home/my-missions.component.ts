import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';

import { MyMissionsResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { planningDays } from '../planning/planning-model';
import { MyMissionCardComponent } from './my-mission-card.component';
import { myEditions, NO_MISSION, NOT_LINKED } from './my-missions';

/** Every mission of the user: the editions to come first, the past ones folded. */
@Component({
  selector: 'app-my-missions',
  imports: [NgTemplateOutlet, RouterLink, MyMissionCardComponent],
  template: `
    <div class="flex flex-column gap-4">
      @for (edition of upcoming(); track edition.occurrence.id) {
        <ng-container [ngTemplateOutlet]="editionBlock" [ngTemplateOutletContext]="{ edition }" />
      } @empty {
        <p class="m-0 text-color-secondary">{{ emptyMessage() }}</p>
      }
      @if (past().length) {
        <details>
          <summary class="cursor-pointer font-semibold">
            Évènements passés ({{ past().length }})
          </summary>
          <div class="flex flex-column gap-4 mt-3">
            @for (edition of past(); track edition.occurrence.id) {
              <ng-container
                [ngTemplateOutlet]="editionBlock"
                [ngTemplateOutletContext]="{ edition }"
              />
            }
          </div>
        </details>
      }
    </div>

    <ng-template #editionBlock let-edition="edition">
      <section class="flex flex-column gap-2">
        <div class="flex flex-wrap align-items-baseline justify-content-between gap-2">
          <h2 class="m-0 text-lg">{{ store.occurrenceLabel(edition.occurrence.id) }}</h2>
          <a
            routerLink="/event-dashboard"
            [queryParams]="{ occurrence_id: edition.occurrence.id, dashboard_widget: 'planning' }"
            class="text-sm"
            >Tout le planning</a
          >
        </div>
        @for (day of days(edition); track day.key) {
          <h3 class="m-0 text-sm font-semibold text-color-secondary">
            {{ day.name }}{{ day.name && day.date ? ' · ' : '' }}{{ day.date }}
          </h3>
          @for (moment of day.moments; track moment.label) {
            @for (mission of moment.missions; track mission.id) {
              <app-my-mission-card
                [mission]="mission"
                [volunteerId]="mine().volunteer_id ?? null"
              />
            }
          }
        }
      </section>
    </ng-template>
  `,
})
export class MyMissionsComponent {
  readonly store = inject(ReferenceDataStore);

  readonly mine = input.required<MyMissionsResponse>();

  private readonly editions = computed(() =>
    myEditions(this.mine().missions, this.store.occurrencesById(), new Date()),
  );
  readonly upcoming = computed(() => this.editions().filter((item) => !item.isPast));
  readonly past = computed(() => this.editions().filter((item) => item.isPast));
  readonly emptyMessage = computed(() => {
    if (this.mine().volunteer_id == null) return NOT_LINKED;
    return this.past().length ? 'Aucune mission à venir.' : NO_MISSION;
  });

  days(edition: ReturnType<typeof myEditions>[number]) {
    return planningDays(edition.missions, edition.occurrence.date);
  }
}
