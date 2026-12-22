import { Component, computed, inject } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { Observable } from 'rxjs';

import {
  ProofStateRequest,
  ProofStateResponse,
  ProofStatesClient,
} from '../../../../core/api/api-client';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { buttonSeverity } from '../../../../shared/severities';
import { EditDialogComponent } from '../shared/edit-dialog.component';
import { CardTexts, EditableCard } from '../shared/editable-card';
import { ProofStateFieldsComponent, ProofStateForm } from './proof-state-fields.component';

@Component({
  selector: 'app-proof-states-card',
  imports: [
    ButtonModule,
    CardModule,
    TableModule,
    TagModule,
    EditDialogComponent,
    ProofStateFieldsComponent,
  ],
  template: `
    <p-card header="États des justificatifs">
      <div class="flex justify-content-end mb-3">
        <p-button label="Nouvel état" icon="pi pi-plus" size="small" (onClick)="openNew()" />
      </div>
      <p-table [value]="items()" [loading]="loading()" [stripedRows]="true">
        <ng-template #header>
          <tr>
            <th style="width: 4rem"></th>
            <th>Nom</th>
            <th>Description</th>
            <th>Règles</th>
            <th style="width: 4rem"></th>
          </tr>
        </ng-template>
        <ng-template #body let-item>
          <tr>
            <td>
              <p-button
                [icon]="item.icon"
                [severity]="severity(item.color)"
                [rounded]="true"
                size="small"
                [disabled]="true"
              />
            </td>
            <td>{{ item.name }}</td>
            <td>{{ item.description }}</td>
            <td>
              <div class="flex flex-wrap gap-1">
                @if (item.is_default) {
                  <p-tag value="défaut" />
                }
                @if (item.allow_manual_assignation) {
                  <p-tag value="manuel" severity="info" />
                }
                @if (item.require_comment) {
                  <p-tag value="commentaire" severity="warn" />
                }
                @if (item.valid_for_budget) {
                  <p-tag value="budget" severity="success" />
                }
                @if (item.valid_for_report) {
                  <p-tag value="note de frais" severity="success" />
                }
                @if (item.mark_as_paid) {
                  <p-tag value="payé" severity="contrast" />
                }
                @if (item.editable_by_owner) {
                  <p-tag value="modifiable" severity="secondary" />
                }
              </div>
            </td>
            <td><p-button icon="pi pi-pencil" [text]="true" (onClick)="openEdit(item)" /></td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td colspan="5">Aucun état</td>
          </tr>
        </ng-template>
      </p-table>
    </p-card>

    <app-edit-dialog
      [header]="dialogHeader()"
      [(visible)]="dialogVisible"
      width="30rem"
      [saving]="saving()"
      [valid]="!!form().name.trim()"
      (save)="save()"
    >
      <app-proof-state-fields [(form)]="form" />
    </app-edit-dialog>
  `,
})
export class ProofStatesCardComponent extends EditableCard<ProofStateResponse, ProofStateForm> {
  private readonly client = inject(ProofStatesClient);
  private readonly store = inject(ReferenceDataStore);

  protected readonly severity = buttonSeverity;

  readonly dialogHeader = computed(() => (this.editing() ? "Modifier l'état" : 'Nouvel état'));

  protected texts(): CardTexts {
    return {
      loadFailed: 'Impossible de charger les états',
      created: 'État créé',
      updated: 'État mis à jour',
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
