import { Component, computed, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MultiSelectModule } from 'primeng/multiselect';
import { SelectModule } from 'primeng/select';

import { StaffFilter, TeamResponse } from '../../../core/api/api-client';
import { STAFF_OPTIONS } from '../mailing-model';
import { NO_TEAM } from './send-model';

/** Who receives the email. Every criterion left empty keeps everyone. */
@Component({
  selector: 'app-recipient-filter-form',
  imports: [FormsModule, MultiSelectModule, SelectModule],
  template: `
    <div class="grid">
      <div class="col-12 md:col-4 flex flex-column gap-1">
        <label for="filter-teams" class="text-sm font-semibold">Équipes</label>
        <p-multiselect
          inputId="filter-teams"
          [options]="teamOptions()"
          [(ngModel)]="teamIds"
          optionLabel="label"
          optionValue="value"
          placeholder="Toutes les équipes"
          display="chip"
          [showClear]="true"
          appendTo="body"
          styleClass="w-full"
        />
      </div>
      <div class="col-12 md:col-4 flex flex-column gap-1">
        <label for="filter-staff" class="text-sm font-semibold">Staff</label>
        <p-select
          inputId="filter-staff"
          [options]="staffOptions"
          [(ngModel)]="staff"
          optionLabel="label"
          optionValue="value"
          appendTo="body"
          styleClass="w-full"
        />
      </div>
      <div class="col-12 md:col-4 flex flex-column gap-1">
        <label for="filter-options" class="text-sm font-semibold">Options payées</label>
        <p-multiselect
          inputId="filter-options"
          [options]="options()"
          [(ngModel)]="optionTitles"
          placeholder="Avec ou sans option"
          display="chip"
          [showClear]="true"
          [filter]="options().length > 8"
          appendTo="body"
          styleClass="w-full"
        />
        <span class="text-xs text-color-secondary">Au moins une des options choisies.</span>
      </div>
    </div>
  `,
})
export class RecipientFilterFormComponent {
  readonly teams = input.required<TeamResponse[]>();
  readonly options = input.required<string[]>();

  readonly teamIds = model.required<number[]>();
  readonly staff = model.required<StaffFilter>();
  readonly optionTitles = model.required<string[]>();

  readonly staffOptions = STAFF_OPTIONS;
  readonly teamOptions = computed(() => [
    { label: 'Sans équipe', value: NO_TEAM },
    ...this.teams().map((team) => ({ label: team.name, value: team.id })),
  ]);
}
