import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';

import {
  ProofStateRequest,
  ProofStateResponse,
  ProofStatesClient,
} from '../../../../core/api/api-client';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { apiErrorMessage } from '../../../../core/utils/api-error';
import { ICON_NAMES, SEVERITIES } from '../../../../shared/icons';
import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';

type Severity =
  'success' | 'info' | 'warn' | 'danger' | 'help' | 'primary' | 'secondary' | 'contrast';

interface ProofStateForm {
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

@Component({
  selector: 'app-proof-states-card',
  imports: [
    NoTouchAutofocusDirective,
    FormsModule,
    ButtonModule,
    CardModule,
    CheckboxModule,
    DialogModule,
    InputTextModule,
    SelectModule,
    TableModule,
    TagModule,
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

    <p-dialog
      [header]="dialogHeader()"
      [modal]="true"
      [visible]="dialogVisible()"
      (visibleChange)="dialogVisible.set($event)"
      [style]="{ width: '30rem' }"
    >
      <div class="flex flex-column gap-3">
        <label class="flex flex-column gap-1">
          <span>Nom</span>
          <input pInputText [ngModel]="form().name" (ngModelChange)="updateForm('name', $event)" />
        </label>
        <label class="flex flex-column gap-1">
          <span>Description</span>
          <input
            pInputText
            [ngModel]="form().description"
            (ngModelChange)="updateForm('description', $event)"
          />
        </label>
        <div class="flex gap-2">
          <label class="flex flex-column gap-1 flex-1">
            <span>Icône</span>
            <p-select
              [options]="icons"
              [ngModel]="form().icon.replace('pi ', '')"
              (ngModelChange)="updateForm('icon', 'pi ' + $event)"
              [filter]="true"
              appendTo="body"
              styleClass="w-full"
            >
              <ng-template #selectedItem let-icon
                ><i class="pi {{ icon }} mr-2"></i>{{ icon }}</ng-template
              >
              <ng-template #item let-icon><i class="pi {{ icon }} mr-2"></i>{{ icon }}</ng-template>
            </p-select>
          </label>
          <label class="flex flex-column gap-1 flex-1">
            <span>Couleur</span>
            <p-select
              [options]="severities"
              [ngModel]="form().color"
              (ngModelChange)="updateForm('color', $event)"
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
              (ngModelChange)="updateForm(flag.key, $event)"
            />
            <label [for]="'flag-' + flag.key" class="ml-2">{{ flag.label }}</label>
          </div>
        }
      </div>
      <ng-template #footer>
        <p-button
          label="Annuler"
          severity="secondary"
          [text]="true"
          (onClick)="dialogVisible.set(false)"
        />
        <p-button
          label="Enregistrer"
          [loading]="saving()"
          [disabled]="!form().name.trim()"
          (onClick)="save()"
        />
      </ng-template>
    </p-dialog>
  `,
})
export class ProofStatesCardComponent implements OnInit {
  private readonly client = inject(ProofStatesClient);
  private readonly store = inject(ReferenceDataStore);
  private readonly messageService = inject(MessageService);

  readonly icons = ICON_NAMES;
  readonly severities = SEVERITIES;
  readonly flags = FLAGS;
  readonly items = signal<ProofStateResponse[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly dialogVisible = signal(false);
  readonly editing = signal<ProofStateResponse | null>(null);
  readonly form = signal<ProofStateForm>(this.emptyForm());
  readonly dialogHeader = computed(() => (this.editing() ? "Modifier l'état" : 'Nouvel état'));

  ngOnInit(): void {
    this.load();
  }

  tagSeverity(color: string): 'success' | 'info' | 'warn' | 'danger' | 'secondary' | 'contrast' {
    if (color === 'help') return 'info';
    if (color === 'primary') return 'contrast';
    return this.severity(color) as
      'success' | 'info' | 'warn' | 'danger' | 'secondary' | 'contrast';
  }

  severity(color: string): Severity {
    return (color || 'secondary') as Severity;
  }

  load(): void {
    this.loading.set(true);
    this.client.get_proof_states(false).subscribe({
      next: (items) => {
        this.items.set(items);
        this.store.proofStates.set(items);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast('error', apiErrorMessage(error, 'Impossible de charger les états'));
      },
    });
  }

  openNew(): void {
    this.editing.set(null);
    this.form.set(this.emptyForm());
    this.dialogVisible.set(true);
  }

  openEdit(item: ProofStateResponse): void {
    this.editing.set(item);
    this.form.set({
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
    });
    this.dialogVisible.set(true);
  }

  updateForm<K extends keyof ProofStateForm>(field: K, value: ProofStateForm[K]): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }

  save(): void {
    const form = this.form();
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
    const editing = this.editing();
    this.saving.set(true);
    (editing
      ? this.client.update_proof_state(editing.id, body)
      : this.client.create_proof_state(body)
    ).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialogVisible.set(false);
        this.toast('success', editing ? 'État mis à jour' : 'État créé');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast('error', apiErrorMessage(error, "Impossible d'enregistrer l'état"));
      },
    });
  }

  private emptyForm(): ProofStateForm {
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

  private toast(severity: 'success' | 'error', summary: string): void {
    this.messageService.add({ severity, summary, life: 3000 });
  }
}
