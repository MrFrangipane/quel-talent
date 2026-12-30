import { NgTemplateOutlet } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { MultiSelectModule } from 'primeng/multiselect';
import { SelectModule } from 'primeng/select';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';

import { StaffFilter } from '../../core/api/api-client';
import { LayoutService } from '../../core/layout.service';
import { SearchFieldComponent } from '../../shared/components/search-field.component';
import { PeopleFilters } from './people-filters';
import { PeopleStore } from './people.store';

/** The status chips, the filters and the search above the list. What is projected goes between them. */
@Component({
  selector: 'app-people-filters',
  imports: [
    NgTemplateOutlet,
    FormsModule,
    ButtonModule,
    MultiSelectModule,
    SelectModule,
    TagModule,
    TooltipModule,
    SearchFieldComponent,
  ],
  host: { class: 'flex flex-column gap-3' },
  templateUrl: './people-filters.component.html',
  styles: `
    .count-chip {
      padding: 0;
      border: 2px solid transparent;
      border-radius: 8px;
      background: none;
      cursor: pointer;
      display: inline-flex;
    }
    .count-chip:hover {
      filter: brightness(0.95);
    }
    .count-chip:focus-visible {
      outline: 2px solid var(--p-primary-color);
      outline-offset: 1px;
    }
    .count-chip--active {
      border-color: var(--p-text-color);
    }
  `,
})
export class PeopleFiltersComponent {
  readonly store = inject(PeopleStore);
  readonly filters = inject(PeopleFilters);
  readonly phone = inject(LayoutService).isMobile;

  /** On phones: the filters are unfolded. */
  readonly open = signal(false);
  readonly staffChoices = [
    { label: 'Staff et non-staff', value: StaffFilter.All },
    { label: 'Staff seulement', value: StaffFilter.Only },
    { label: 'Sans le staff', value: StaffFilter.Exclude },
  ];
}
