import { Component, computed, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import { TooltipModule } from 'primeng/tooltip';
import { Observable } from 'rxjs';

import { EventRequest, EventResponse, EventsClient } from '../../../../core/api/api-client';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { EmojiPickerComponent } from '../../../../shared/components/emoji-picker.component';
import { LoadStateComponent } from '../../../../shared/components/load-state.component';
import { EVENT_EMOJIS } from '../../../../shared/emoji-suggestions';
import { EditDialogComponent } from '../shared/edit-dialog.component';
import { CardTexts, EditableCard } from '../shared/editable-card';

interface EventForm {
  name: string;
  emoji: string;
}

@Component({
  selector: 'app-events-card',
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
    <p-card header="Évènements">
      <div class="flex justify-content-end mb-3">
        <p-button label="Nouvel évènement" icon="pi pi-plus" size="small" (onClick)="openNew()" />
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
                <td>{{ item.emoji }}</td>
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
                <td colspan="3" class="empty-message">Aucun évènement pour l'instant.</td>
              </tr>
            </ng-template>
          </p-table>
        </ng-template>
      </app-load-state>
    </p-card>

    <app-edit-dialog
      [header]="dialogHeader()"
      [(visible)]="dialogVisible"
      [unsavedChanges]="snapshot.changed()"
      [saving]="saving()"
      [valid]="!!form().name.trim() && !!form().emoji"
      (save)="save()"
    >
      <div class="flex flex-column gap-1">
        <label for="event-emoji">Emoji</label>
        <app-emoji-picker
          inputId="event-emoji"
          [suggestions]="suggestions"
          [emoji]="form().emoji"
          (emojiChange)="updateForm('emoji', $event)"
        />
      </div>
      <label class="flex flex-column gap-1">
        <span>Nom</span>
        <input pInputText [ngModel]="form().name" (ngModelChange)="updateForm('name', $event)" />
      </label>
    </app-edit-dialog>
  `,
})
export class EventsCardComponent extends EditableCard<EventResponse, EventForm> {
  private readonly client = inject(EventsClient);
  private readonly store = inject(ReferenceDataStore);

  readonly suggestions = EVENT_EMOJIS;
  readonly dialogHeader = computed(() =>
    this.editing() ? "Modifier l'évènement" : 'Nouvel évènement',
  );

  protected texts(): CardTexts {
    return {
      loadFailed: 'Impossible de charger les évènements',
      saveFailed: "Impossible d'enregistrer l'évènement",
    };
  }

  protected emptyForm(): EventForm {
    return { name: '', emoji: '' };
  }

  protected toForm(item: EventResponse): EventForm {
    return { name: item.name, emoji: item.emoji };
  }

  protected fetch(): Observable<EventResponse[]> {
    return this.client.get_events();
  }

  protected send(form: EventForm, editing: EventResponse | null): Observable<EventResponse> {
    const body = new EventRequest({ name: form.name.trim(), emoji: form.emoji });
    return editing ? this.client.update_event(editing.id, body) : this.client.create_event(body);
  }

  protected override onLoaded(items: EventResponse[]): void {
    this.store.events.set(items);
  }
}
