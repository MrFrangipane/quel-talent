import { inject, Injectable } from '@angular/core';
import { Observable, tap } from 'rxjs';

import {
  DepartmentRequest,
  DepartmentResponse,
  DepartmentsClient,
  ExpenseTypesClient,
  IncomeTypesClient,
  TypeRequest,
  TypeResponse,
} from '../../../../core/api/api-client';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { CardTexts } from '../shared/editable-card';

export type IconItem = DepartmentResponse | TypeResponse;
export type IconItemKind = 'department' | 'expense' | 'income';

interface IconItemLabels extends CardTexts {
  title: string;
  new: string;
  edit: string;
  empty: string;
  /** Icon proposed for a new item. */
  icon: string;
}

const TYPE_LABELS = {
  new: 'Nouveau type',
  edit: 'Modifier le type',
  empty: 'Aucun type',
  icon: 'pi-tag',
  loadFailed: 'Impossible de charger les types',
  created: 'Type créé',
  updated: 'Type mis à jour',
  saveFailed: "Impossible d'enregistrer le type",
};

export const ICON_ITEM_LABELS: Record<IconItemKind, IconItemLabels> = {
  department: {
    title: 'Pôles',
    new: 'Nouveau pôle',
    edit: 'Modifier le pôle',
    empty: 'Aucun pôle',
    icon: 'pi-flag',
    loadFailed: 'Impossible de charger les pôles',
    created: 'Pôle créé',
    updated: 'Pôle mis à jour',
    saveFailed: "Impossible d'enregistrer le pôle",
  },
  expense: { title: 'Types de dépense', ...TYPE_LABELS },
  income: { title: 'Types de recette', ...TYPE_LABELS },
};

/** Lists and saves each kind; a list read here refreshes the reference data too. */
@Injectable({ providedIn: 'root' })
export class IconItemsApi {
  private readonly departments = inject(DepartmentsClient);
  private readonly expenseTypes = inject(ExpenseTypesClient);
  private readonly incomeTypes = inject(IncomeTypesClient);
  private readonly store = inject(ReferenceDataStore);

  list(kind: IconItemKind): Observable<IconItem[]> {
    switch (kind) {
      case 'department':
        return this.departments
          .get_departments()
          .pipe(tap((items) => this.store.departments.set(items)));
      case 'expense':
        return this.expenseTypes
          .get_expense_types()
          .pipe(tap((items) => this.store.expenseTypes.set(items)));
      case 'income':
        return this.incomeTypes
          .get_income_types()
          .pipe(tap((items) => this.store.incomeTypes.set(items)));
    }
  }

  /** Creates the item when `id` is null. */
  save(kind: IconItemKind, id: number | null, name: string, icon: string): Observable<IconItem> {
    switch (kind) {
      case 'department': {
        const body = new DepartmentRequest({ name, icon });
        return id === null
          ? this.departments.create_department(body)
          : this.departments.update_department(id, body);
      }
      case 'expense': {
        const body = new TypeRequest({ name, icon });
        return id === null
          ? this.expenseTypes.create_expense_type(body)
          : this.expenseTypes.update_expense_type(id, body);
      }
      case 'income': {
        const body = new TypeRequest({ name, icon });
        return id === null
          ? this.incomeTypes.create_income_type(body)
          : this.incomeTypes.update_income_type(id, body);
      }
    }
  }
}
