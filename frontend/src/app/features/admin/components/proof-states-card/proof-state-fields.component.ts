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
  templateUrl: './proof-state-fields.component.html',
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
