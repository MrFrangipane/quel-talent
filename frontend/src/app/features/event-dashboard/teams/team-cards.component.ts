import { Component, computed, input, model } from '@angular/core';

import { TeamResponse } from '../../../core/api/api-client';
import { AttendeeRow, countRows, Headcount, TeamFilter } from './attendee-rows';

interface TeamCard {
  filter: TeamFilter;
  name: string;
  color: string | null;
  headcount: Headcount;
}

/** Headcount of every team at a glance; a card filters the attendees on its team. */
@Component({
  selector: 'app-team-cards',
  template: `
    <div class="cards" role="group" aria-label="Filtrer par équipe">
      @for (card of cards(); track card.filter) {
        <button
          type="button"
          class="card"
          [class.card--active]="filter() === card.filter"
          [class.card--warning]="card.filter === 'none' && card.headcount.total"
          [attr.aria-pressed]="filter() === card.filter"
          (click)="filter.set(filter() === card.filter ? null : card.filter)"
        >
          <span class="name">
            @if (card.color) {
              <span class="dot" [style.background]="card.color"></span>
            }
            {{ card.name }}
          </span>
          <span>
            <strong>{{ card.headcount.total }}</strong>
            <span class="staff">dont {{ card.headcount.staff }} staff</span>
          </span>
        </button>
      }
    </div>
  `,
  styles: `
    /* Phones: one row that scrolls sideways. Wider screens: as many rows as needed. */
    .cards {
      display: flex;
      gap: 0.5rem;
      overflow-x: auto;
      padding: 2px;
    }
    .card {
      display: flex;
      flex: 0 0 auto;
      flex-direction: column;
      gap: 0.25rem;
      min-width: 8rem;
      max-width: 14rem;
      padding: 0.5rem 0.75rem;
      font: inherit;
      text-align: left;
      color: inherit;
      cursor: pointer;
      background: var(--p-content-background);
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-border-radius-md);
    }
    .card:hover {
      background: var(--p-content-hover-background);
    }
    .card:focus-visible {
      outline: 2px solid var(--p-primary-color);
    }
    .card--warning {
      border-color: var(--p-orange-400);
    }
    .card--active {
      border-color: var(--p-primary-color);
      box-shadow: 0 0 0 1px var(--p-primary-color);
    }
    .name {
      max-width: 100%;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      font-size: 0.875rem;
    }
    .dot {
      display: inline-block;
      width: 0.75rem;
      height: 0.75rem;
      margin-right: 0.25rem;
      border-radius: 50%;
      vertical-align: middle;
    }
    .staff {
      margin-left: 0.25rem;
      font-size: 0.75rem;
      color: var(--p-text-muted-color);
    }
    @media (min-width: 768px) {
      .cards {
        flex-wrap: wrap;
      }
    }
  `,
})
export class TeamCardsComponent {
  readonly rows = input.required<AttendeeRow[]>();
  readonly teams = input.required<TeamResponse[]>();
  readonly filter = model<TeamFilter>(null);

  readonly cards = computed<TeamCard[]>(() => {
    const rows = this.rows();
    return [
      { filter: null, name: 'Tous', color: null, headcount: countRows(rows) },
      {
        filter: 'none',
        name: 'Sans équipe',
        color: null,
        headcount: countRows(rows.filter((row) => !row.team)),
      },
      ...this.teams().map((team) => ({
        filter: team.id,
        name: team.name,
        color: team.color,
        headcount: countRows(rows.filter((row) => row.team?.id === team.id)),
      })),
    ];
  });
}
