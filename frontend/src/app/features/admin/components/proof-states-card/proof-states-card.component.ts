import { Component, computed, inject } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';
import { Observable } from 'rxjs';

import {
  ProofStateRequest,
  ProofStateResponse,
  ProofStatesClient,
} from '../../../../core/api/api-client';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { LoadStateComponent } from '../../../../shared/components/load-state.component';
import { buttonSeverity } from '../../../../shared/severities';
import { EditDialogComponent } from '../shared/edit-dialog.component';
import { CardTexts, EditableCard } from '../shared/editable-card';
import { ProofStateFieldsComponent, ProofStateForm } from './proof-state-fields.component';

@Component({
  selector: 'app-proof-states-card',
  imports: [
    TooltipModule,
    ButtonModule,
    CardModule,
    TableModule,
    TagModule,
    LoadStateComponent,
    EditDialogComponent,
    ProofStateFieldsComponent,
  ],
  templateUrl: './proof-states-card.component.html',
})
export class ProofStatesCardComponent extends EditableCard<ProofStateResponse, ProofStateForm> {
  private readonly client = inject(ProofStatesClient);
  private readonly store = inject(ReferenceDataStore);

  protected readonly severity = buttonSeverity;

  readonly dialogHeader = computed(() => (this.editing() ? "Modifier l'état" : 'Nouvel état'));

  protected texts(): CardTexts {
    return {
      loadFailed: 'Impossible de charger les états',
      saveFailed: "Impossible d'enregistrer l'état",
    };
  }

  protected emptyForm(): ProofStateForm {
    return {
      name: '',
      description: '',
      icon: 'pi pi-circle',
      color: 'secondary',
      allowManualAssignation: true,
      requireComment: false,
      validForBudget: true,
      validForReport: false,
      markAsPaid: false,
      isDefault: false,
      editableByOwner: false,
    };
  }

  protected toForm(item: ProofStateResponse): ProofStateForm {
    return {
      name: item.name,
      description: item.description,
      icon: item.icon,
      color: item.color,
      allowManualAssignation: item.allow_manual_assignation,
      requireComment: item.require_comment,
      validForBudget: item.valid_for_budget,
      validForReport: item.valid_for_report,
      markAsPaid: item.mark_as_paid,
      isDefault: item.is_default,
      editableByOwner: item.editable_by_owner,
    };
  }

  protected fetch(): Observable<ProofStateResponse[]> {
    return this.client.get_proof_states(false);
  }

  protected send(
    form: ProofStateForm,
    editing: ProofStateResponse | null,
  ): Observable<ProofStateResponse> {
    const body = new ProofStateRequest({
      name: form.name.trim(),
      description: form.description.trim(),
      icon: form.icon,
      color: form.color,
      allow_manual_assignation: form.allowManualAssignation,
      require_comment: form.requireComment,
      valid_for_budget: form.validForBudget,
      valid_for_report: form.validForReport,
      mark_as_paid: form.markAsPaid,
      is_default: form.isDefault,
      editable_by_owner: form.editableByOwner,
    });
    return editing
      ? this.client.update_proof_state(editing.id, body)
      : this.client.create_proof_state(body);
  }

  protected override onLoaded(items: ProofStateResponse[]): void {
    this.store.proofStates.set(items);
  }
}
