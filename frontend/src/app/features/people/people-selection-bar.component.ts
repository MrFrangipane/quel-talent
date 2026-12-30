import { Component, inject, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { MenuModule } from 'primeng/menu';

import { plural } from '../../core/utils/plural';
import { PeopleActions } from './people-actions';
import { PeopleEmails } from './people-emails';
import { PeopleSelection } from './people-selection';
import { PeopleTeams } from './people-teams';
import { PeopleStore } from './people.store';
import { TemplatePickerComponent } from './template-picker.component';

/** How many people are ticked, and what can be done with them. */
@Component({
  selector: 'app-people-selection-bar',
  imports: [ButtonModule, MenuModule, TemplatePickerComponent],
  host: {
    class: 'flex flex-column gap-2 p-2 border-round surface-100',
    role: 'region',
    'aria-label': 'Sélection',
  },
  templateUrl: './people-selection-bar.component.html',
  styles: `
    /* Under the table and kept on screen: appearing does not move the rows being ticked. */
    :host {
      position: sticky;
      bottom: 0.5rem;
      z-index: 2;
      box-shadow: 0 2px 12px rgb(0 0 0 / 15%);
    }
    .team-dot {
      display: inline-block;
      width: 0.75rem;
      height: 0.75rem;
      margin-right: 0.5rem;
      border-radius: 50%;
      vertical-align: middle;
    }
  `,
})
export class PeopleSelectionBarComponent {
  readonly store = inject(PeopleStore);
  readonly selection = inject(PeopleSelection);
  readonly teams = inject(PeopleTeams);
  readonly emails = inject(PeopleEmails);
  readonly actions = inject(PeopleActions);

  readonly templateChosen = output<number | null>();
  readonly plural = plural;
}
