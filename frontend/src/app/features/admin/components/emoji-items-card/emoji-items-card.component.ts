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
import { EmojiPickerComponent } from '../../../../shared/components/emoji-picker.component';
import { EMOJI_ITEM_LABELS, EmojiItem, EmojiItemKind, EmojiItemsApi } from './emoji-items';

interface EmojiItemForm {
  name: string;
  emoji: string;
}

/** Pôles, expense types and income types are all a name and an emoji: one card, three kinds. */
@Component({
  selector: 'app-emoji-items-card',
  imports: [
    TooltipModule,
    FormsModule,
    ButtonModule,
    CardModule,
    InputTextModule,
    LoadStateComponent,
    TableModule,
    EditDialogComponent,
    EmojiPickerComponent,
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
                <th style="width: 4rem">Emoji</th>
                <th>Nom</th>
                <th pFrozenColumn alignFrozen="right" style="width: 4rem"></th>
              </tr>
            </ng-template>
            <ng-template #body let-item>
              <tr>
                <td>
                  <span class="" aria-hidden="true">{{ item.emoji }}</span>
                </td>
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
      [valid]="!!form().name.trim() && !!form().emoji"
      (save)="save()"
    >
      <label class="flex flex-column gap-1">
        <span>Nom</span>
        <input pInputText [ngModel]="form().name" (ngModelChange)="updateForm('name', $event)" />
      </label>
      <div class="flex flex-column gap-1">
        <label for="item-emoji">Emoji</label>
        <app-emoji-picker
          inputId="item-emoji"
          [suggestions]="labels().suggestions"
          [emoji]="form().emoji"
          (emojiChange)="updateForm('emoji', $event)"
        />
      </div>
    </app-edit-dialog>
  `,
})
export class EmojiItemsCardComponent extends EditableCard<EmojiItem, EmojiItemForm> {
  private readonly api = inject(EmojiItemsApi);

  readonly kind = input.required<EmojiItemKind>();
  readonly labels = computed(() => EMOJI_ITEM_LABELS[this.kind()]);

  protected texts(): CardTexts {
    return this.labels();
  }

  protected emptyForm(): EmojiItemForm {
    return { name: '', emoji: this.labels().emoji };
  }

  protected toForm(item: EmojiItem): EmojiItemForm {
    return { name: item.name, emoji: item.emoji };
  }

  protected fetch(): Observable<EmojiItem[]> {
    return this.api.list(this.kind());
  }

  protected send(form: EmojiItemForm, editing: EmojiItem | null): Observable<EmojiItem> {
    return this.api.save(this.kind(), editing?.id ?? null, form.name.trim(), form.emoji);
  }
}
