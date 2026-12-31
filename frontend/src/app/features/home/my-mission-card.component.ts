import { Component, computed, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';

import { MyMissionResponse } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { fromApiDate } from '../../core/utils/dates';
import { PersonBadgeComponent } from '../planning/person-badge.component';
import { longDate, missionTime, startsAtNight, nightHint } from '../planning/planning-model';

/** One mission as the person who is on it needs it: when, where, what to know and who with. */
@Component({
  selector: 'app-my-mission-card',
  imports: [RouterLink, PersonBadgeComponent],
  template: `
    <article class="card">
      <div class="card__when">{{ when() }}</div>
      <div class="font-semibold">{{ mission().title }}</div>
      @if (night()) {
        <div class="text-sm">{{ night() }}</div>
      }
      <div class="flex flex-wrap column-gap-3 text-sm text-color-secondary">
        <a
          class="text-color-secondary"
          routerLink="/event-dashboard"
          [queryParams]="{ edition_id: mission().edition_id, dashboard_widget: 'planning' }"
          >{{ store.editionLabel(mission().edition_id) }}</a
        >
        @if (mission().place) {
          <span><i class="pi pi-map-marker text-xs mr-1"></i>{{ mission().place }}</span>
        }
        @if (department(); as department) {
          <span
            ><span class="text-xs mr-1" aria-hidden="true">{{ department.emoji }}</span
            >{{ department.name }}</span
          >
        }
      </div>
      @if (myNote()) {
        <div class="text-sm"><span class="font-semibold">Pour vous :</span> {{ myNote() }}</div>
      }
      @if (mission().note) {
        <div class="text-sm" style="white-space: pre-line">{{ mission().note }}</div>
      }
      @if (others().length) {
        <div class="flex flex-wrap align-items-center gap-2 text-sm">
          <span class="text-color-secondary">Avec</span>
          @for (person of others(); track person.user_id) {
            <span class="inline-flex align-items-center gap-1">
              <app-person-badge [userId]="person.user_id" [name]="person.name" />{{ person.name }}
            </span>
          }
        </div>
      }
    </article>
  `,
  styles: `
    .card {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      padding: 0.75rem;
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-content-border-radius);
      background: var(--p-content-background);
      overflow-wrap: anywhere;
    }

    .card__when {
      font-size: 0.875rem;
      font-weight: 600;
      color: var(--p-primary-color);
    }
  `,
})
export class MyMissionCardComponent {
  readonly store = inject(ReferenceDataStore);
  private readonly authService = inject(AuthService);

  readonly mission = input.required<MyMissionResponse>();
  private readonly userId = computed(() => this.authService.currentUser()?.id);

  readonly department = computed(() =>
    this.store.departmentsById().get(this.mission().department_id ?? 0),
  );
  readonly when = computed(() => {
    const mission = this.mission();
    const day = mission.day ? longDate(mission.day) : 'Sans horaire';
    return [day, missionTime(mission)].filter(Boolean).join(' · ');
  });
  /** « 00:30 » under the 30th is easily taken for the night before. */
  readonly night = computed(() => {
    const { day, start } = this.mission();
    if (!day || !start || !startsAtNight(start)) return '';
    return nightHint(fromApiDate(day), start, '');
  });
  readonly myNote = computed(
    () => this.mission().assignments.find((item) => item.user_id === this.userId())?.note,
  );
  readonly others = computed(() =>
    this.mission().assignments.filter((item) => item.user_id !== this.userId()),
  );
}
