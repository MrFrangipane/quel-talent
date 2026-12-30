import { Component, computed, inject, input } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import { TooltipModule } from 'primeng/tooltip';
import { Observable } from 'rxjs';
import { LoadStateComponent } from '../../../../shared/components/load-state.component';

import { EditDialogComponent } from '../shared/edit-dialog.component';
import { CardTexts, EditableCard } from '../shared/editable-card';
import { IconPickerComponent } from '../shared/icon-picker.component';
import { ICON_ITEM_LABELS, IconItem, IconItemKind, IconItemsApi } from './icon-items';

interface IconItemForm {
  name: string;
  icon: string;
}

/** Pôles, expense types and income types are all a name and an icon: one card, three kinds. */
@Component({
  selector: 'app-icon-items-card',
  imports: [
    TooltipModule,
    FormsModule,
    ButtonModule,
    CardModule,
    InputTextModule,
    LoadStateComponent,
    TableModule,
    EditDialogComponent,
    IconPickerComponent,
  ],
  template: `
    <p-card [header]="labels().title">
      <div class="flex justify-content-end mb-3">
        <p-button [label]="labels().new" icon="pi pi-plus" size="small" (onClick)="openNew()" />
      </div>
      <app-load-state [state]="state" shape="table" (retry)="load()">
        <ng-template>
          <p-table [value]="items()" [stripedRows]="true" [scrollable]="true" styleClass="text-sm">
            <ng-template #header>
              <tr>
                <th style="width: 4rem">Icône</th>
                <th>Nom</th>
                <th pFrozenColumn alignFrozen="right" style="width: 4rem"></th>
              </tr>
            </ng-template>
            <ng-template #body let-item>
              <tr>
                <td><i class="pi {{ item.icon }}"></i></td>
                <td>{{ item.name }}</td>
                <td pFrozenColumn alignFrozen="right">
                  <p-button
                    pTooltip="Modifier"
                    tooltipPosition="top"
                    [ariaLabel]="'Modifier ' + item.name"
                    icon="pi pi-pencil"
                    severity="secondary"
                    [text]="true"
                    [rounded]="true"
                    (onClick)="openEdit(item)"
                  />
                </td>
              </tr>
            </ng-template>
            <ng-template #emptymessage>
              <tr>
                <td colspan="3" class="empty-message">{{ labels().empty }}</td>
              </tr>
            </ng-template>
          </p-table>
        </ng-template>
      </app-load-state>
    </p-card>

    <app-edit-dialog
      [header]="editing() ? labels().edit : labels().new"
      [(visible)]="dialogVisible"
      [unsavedChanges]="snapshot.changed()"
      [saving]="saving()"
      [valid]="!!form().name.trim()"
      (save)="save()"
    >
      <label class="flex flex-column gap-1">
        <span>Nom</span>
        <input pInputText [ngModel]="form().name" (ngModelChange)="updateForm('name', $event)" />
      </label>
      <label class="flex flex-column gap-1">
        <span>Icône</span>
        <app-icon-picker [icon]="form().icon" (iconChange)="updateForm('icon', $event)" />
      </label>
    </app-edit-dialog>
  `,
})
export class IconItemsCardComponent extends EditableCard<IconItem, IconItemForm> {
  private readonly api = inject(IconItemsApi);

  readonly kind = input.required<IconItemKind>();
  readonly labels = computed(() => ICON_ITEM_LABELS[this.kind()]);

  protected texts(): CardTexts {
    return this.labels();
  }

  protected emptyForm(): IconItemForm {
    return { name: '', icon: this.labels().icon };
  }

  protected toForm(item: IconItem): IconItemForm {
    return { name: item.name, icon: item.icon.replace(/^pi /, '') };
  }

  protected fetch(): Observable<IconItem[]> {
    return this.api.list(this.kind());
  }

  protected send(form: IconItemForm, editing: IconItem | null): Observable<IconItem> {
    return this.api.save(this.kind(), editing?.id ?? null, form.name.trim(), form.icon);
  }
}
