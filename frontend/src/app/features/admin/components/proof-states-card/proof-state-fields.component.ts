import { Component, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { CheckboxModule } from 'primeng/checkbox';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TagModule } from 'primeng/tag';

import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';
import { SEVERITIES } from '../../../../shared/icons';
import { TagSeverity } from '../../../../shared/severities';
import { IconPickerComponent } from '../shared/icon-picker.component';

export interface ProofStateForm {
  name: string;
  description: string;
  icon: string;
  color: string;
  allowManualAssignation: boolean;
  requireComment: boolean;
  validForBudget: boolean;
  validForReport: boolean;
  markAsPaid: boolean;
  isDefault: boolean;
  editableByOwner: boolean;
}

const FLAGS: { key: keyof ProofStateForm; label: string }[] = [
  { key: 'allowManualAssignation', label: 'Assignable manuellement' },
  { key: 'requireComment', label: 'Commentaire obligatoire' },
  { key: 'validForBudget', label: 'Compte dans le budget' },
  { key: 'validForReport', label: 'Peut aller en note de frais' },
  { key: 'markAsPaid', label: 'État « payé » (note de frais générée)' },
  { key: 'isDefault', label: 'État par défaut des nouvelles dépenses' },
  { key: 'editableByOwner', label: 'Modifiable par le déclarant' },
];

/** Fields of a proof state: how it looks, then the rules it carries. */
@Component({
  selector: 'app-proof-state-fields',
  imports: [
    NoTouchAutofocusDirective,
    FormsModule,
    CheckboxModule,
    InputTextModule,
    SelectModule,
    TagModule,
    IconPickerComponent,
  ],
  host: { class: 'flex flex-column gap-3' },
  template: `
    <label class="flex flex-column gap-1">
      <span>Nom</span>
      <input pInputText [ngModel]="form().name" (ngModelChange)="update('name', $event)" />
    </label>
    <label class="flex flex-column gap-1">
      <span>Description</span>
      <input
        pInputText
        [ngModel]="form().description"
        (ngModelChange)="update('description', $event)"
      />
    </label>
    <div class="flex gap-2">
      <label class="flex flex-column gap-1 flex-1">
        <span>Icône</span>
        <app-icon-picker
          [icon]="form().icon.replace('pi ', '')"
          (iconChange)="update('icon', 'pi ' + $event)"
        />
      </label>
      <label class="flex flex-column gap-1 flex-1">
        <span>Couleur</span>
        <p-select
          [options]="severities"
          [ngModel]="form().color"
          (ngModelChange)="update('color', $event)"
          appendTo="body"
          styleClass="w-full"
        >
          <ng-template #selectedItem let-color
            ><p-tag [value]="color" [severity]="tagSeverity(color)"
          /></ng-template>
          <ng-template #item let-color
            ><p-tag [value]="color" [severity]="tagSeverity(color)"
          /></ng-template>
        </p-select>
      </label>
    </div>
    @for (flag of flags; track flag.key) {
      <div class="flex align-items-center">
        <p-checkbox
          [inputId]="'flag-' + flag.key"
          [binary]="true"
          [ngModel]="form()[flag.key]"
          (ngModelChange)="update(flag.key, $event)"
        />
        <label [for]="'flag-' + flag.key" class="ml-2">{{ flag.label }}</label>
      </div>
    }
  `,
})
export class ProofStateFieldsComponent {
  readonly form = model.required<ProofStateForm>();
  readonly severities = SEVERITIES;
  readonly flags = FLAGS;

  update<K extends keyof ProofStateForm>(field: K, value: ProofStateForm[K]): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }

  /** p-tag knows fewer severities than p-button. */
  tagSeverity(color: string): TagSeverity {
    if (color === 'help') return 'info';
    if (color === 'primary') return 'contrast';
    return (color || 'secondary') as TagSeverity;
  }
}
