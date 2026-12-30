import { Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { TooltipModule } from 'primeng/tooltip';

import {
  MailTemplatesClient,
  MailVariableResponse,
  VariableGroup,
} from '../../../core/api/api-client';

const GROUPS = [
  { id: VariableGroup.Recipient, label: 'Destinataire' },
  { id: VariableGroup.Team, label: 'Équipe' },
  { id: VariableGroup.Edition, label: 'Édition' },
  { id: VariableGroup.Lists, label: 'Listes' },
];

/** What a template may use. A click asks to insert it where the cursor is. */
@Component({
  selector: 'app-variable-chips',
  imports: [ButtonModule, TooltipModule],
  template: `
    @if (failed()) {
      <span class="text-sm text-red-500">Impossible de charger les variables.</span>
    }
    @for (group of groups(); track group.id) {
      <div class="flex flex-wrap align-items-center gap-1 mb-1">
        <span class="text-xs text-color-secondary group">{{ group.label }}</span>
        @for (variable of group.variables; track variable.name) {
          <p-button
            [label]="variable.name"
            size="small"
            severity="secondary"
            [outlined]="true"
            styleClass="py-1 px-2 text-xs font-mono"
            [pTooltip]="variable.description + ' — ex. ' + variable.example"
            tooltipPosition="top"
            (onClick)="insert.emit(snippet(variable))"
          />
        }
      </div>
    }
  `,
  styles: `
    .group {
      width: 5.5rem;
    }
  `,
})
export class VariableChipsComponent {
  private readonly client = inject(MailTemplatesClient);

  /** Shows the fields of this edition; without one, those of every edition. */
  readonly editionId = input<number>();
  readonly insert = output<string>();
  private readonly variables = signal<MailVariableResponse[]>([]);
  readonly failed = signal(false);
  readonly groups = computed(() =>
    GROUPS.map((group) => ({
      ...group,
      variables: this.variables().filter((variable) => variable.group === group.id),
    })).filter((group) => group.variables.length),
  );

  constructor() {
    effect((onCleanup) => {
      const loading = this.client.get_mail_variables(this.editionId()).subscribe({
        next: (variables) => {
          this.failed.set(false);
          this.variables.set(variables);
        },
        error: () => this.failed.set(true),
      });
      onCleanup(() => loading.unsubscribe());
    });
  }

  /** A value is inserted as `{{ name }}`; a condition or a list as its example block. */
  snippet(variable: MailVariableResponse): string {
    return variable.example.startsWith('{%') ? variable.example : `{{ ${variable.name} }}`;
  }
}
