import { Component, computed, inject, input, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { Observable } from 'rxjs';

import {
  ExpenseTypesClient,
  IncomeTypesClient,
  TypeRequest,
  TypeResponse,
} from '../../../../core/api/api-client';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { apiErrorMessage } from '../../../../core/utils/api-error';
import { ICON_NAMES } from '../../../../shared/icons';
import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';

interface TypeForm {
  name: string;
  icon: string;
}

/** Expense types and income types share the same shape: one card, two kinds. */
@Component({
  selector: 'app-types-card',
  imports: [
    NoTouchAutofocusDirective,
    FormsModule,
    ButtonModule,
    CardModule,
    DialogModule,
    InputTextModule,
    SelectModule,
    TableModule,
  ],
  template: `
    <p-card [header]="title()">
      <div class="flex justify-content-end mb-3">
        <p-button label="Nouveau type" icon="pi pi-plus" size="small" (onClick)="openNew()" />
      </div>
      <p-table [value]="items()" [loading]="loading()" [stripedRows]="true">
        <ng-template #header>
          <tr>
            <th style="width: 4rem">Icône</th>
            <th>Nom</th>
            <th style="width: 4rem"></th>
          </tr>
        </ng-template>
        <ng-template #body let-item>
          <tr>
            <td><i class="pi {{ item.icon }}"></i></td>
            <td>{{ item.name }}</td>
            <td><p-button icon="pi pi-pencil" [text]="true" (onClick)="openEdit(item)" /></td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td colspan="3">Aucun type</td>
          </tr>
        </ng-template>
      </p-table>
    </p-card>

    <p-dialog
      [header]="editing() ? 'Modifier le type' : 'Nouveau type'"
      [modal]="true"
      [visible]="dialogVisible()"
      (visibleChange)="dialogVisible.set($event)"
      [style]="{ width: '26rem' }"
    >
      <div class="flex flex-column gap-3">
        <label class="flex flex-column gap-1">
          <span>Nom</span>
          <input pInputText [ngModel]="form().name" (ngModelChange)="updateForm('name', $event)" />
        </label>
        <label class="flex flex-column gap-1">
          <span>Icône</span>
          <p-select
            [options]="icons"
            [ngModel]="form().icon"
            (ngModelChange)="updateForm('icon', $event)"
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
export class TypesCardComponent implements OnInit {
  private readonly expenseClient = inject(ExpenseTypesClient);
  private readonly incomeClient = inject(IncomeTypesClient);
  private readonly store = inject(ReferenceDataStore);
  private readonly messageService = inject(MessageService);

  readonly kind = input<'expense' | 'income'>('expense');
  readonly title = computed(() =>
    this.kind() === 'expense' ? 'Types de dépense' : 'Types de recette',
  );
  readonly icons = ICON_NAMES;
  readonly items = signal<TypeResponse[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly dialogVisible = signal(false);
  readonly editing = signal<TypeResponse | null>(null);
  readonly form = signal<TypeForm>({ name: '', icon: 'pi-tag' });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    const request =
      this.kind() === 'expense'
        ? this.expenseClient.get_expense_types()
        : this.incomeClient.get_income_types();
    request.subscribe({
      next: (items) => {
        this.items.set(items);
        (this.kind() === 'expense' ? this.store.expenseTypes : this.store.incomeTypes).set(items);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast('error', apiErrorMessage(error, 'Impossible de charger les types'));
      },
    });
  }

  openNew(): void {
    this.editing.set(null);
    this.form.set({ name: '', icon: 'pi-tag' });
    this.dialogVisible.set(true);
  }

  openEdit(item: TypeResponse): void {
    this.editing.set(item);
    this.form.set({ name: item.name, icon: item.icon.replace(/^pi /, '') });
    this.dialogVisible.set(true);
  }

  updateForm<K extends keyof TypeForm>(field: K, value: TypeForm[K]): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }

  save(): void {
    const body = new TypeRequest({ name: this.form().name.trim(), icon: this.form().icon });
    const editing = this.editing();
    let request: Observable<TypeResponse>;
    if (this.kind() === 'expense') {
      request = editing
        ? this.expenseClient.update_expense_type(editing.id, body)
        : this.expenseClient.create_expense_type(body);
    } else {
      request = editing
        ? this.incomeClient.update_income_type(editing.id, body)
        : this.incomeClient.create_income_type(body);
    }
    this.saving.set(true);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.dialogVisible.set(false);
        this.toast('success', editing ? 'Type mis à jour' : 'Type créé');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast('error', apiErrorMessage(error, "Impossible d'enregistrer le type"));
      },
    });
  }

  private toast(severity: 'success' | 'error', summary: string): void {
    this.messageService.add({ severity, summary, life: 3000 });
  }
}
