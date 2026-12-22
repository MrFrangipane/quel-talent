import { Component, computed, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import { Observable } from 'rxjs';

import { EventRequest, EventResponse, EventsClient } from '../../../../core/api/api-client';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { EditDialogComponent } from '../shared/edit-dialog.component';
import { CardTexts, EditableCard } from '../shared/editable-card';

interface EventForm {
  name: string;
  emoji: string;
}

@Component({
  selector: 'app-events-card',
  imports: [
    FormsModule,
    ButtonModule,
    CardModule,
    InputTextModule,
    TableModule,
    EditDialogComponent,
  ],
  template: `
    <p-card header="Évènements">
      <div class="flex justify-content-end mb-3">
        <p-button label="Nouvel évènement" icon="pi pi-plus" size="small" (onClick)="openNew()" />
      </div>
      <p-table [value]="items()" [loading]="loading()" [stripedRows]="true">
        <ng-template #header>
          <tr>
            <th style="width: 4rem">Emoji</th>
            <th>Nom</th>
            <th style="width: 4rem"></th>
          </tr>
        </ng-template>
        <ng-template #body let-item>
          <tr>
            <td>{{ item.emoji }}</td>
            <td>{{ item.name }}</td>
            <td><p-button icon="pi pi-pencil" [text]="true" (onClick)="openEdit(item)" /></td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td colspan="3">Aucun évènement</td>
          </tr>
        </ng-template>
      </p-table>
    </p-card>

    <app-edit-dialog
      [header]="dialogHeader()"
      [(visible)]="dialogVisible"
      [saving]="saving()"
      [valid]="!!form().name.trim() && !!form().emoji.trim()"
      (save)="save()"
    >
      <label class="flex flex-column gap-1">
        <span>Emoji</span>
        <input pInputText [ngModel]="form().emoji" (ngModelChange)="updateForm('emoji', $event)" />
      </label>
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

  readonly dialogHeader = computed(() =>
    this.editing() ? "Modifier l'évènement" : 'Nouvel évènement',
  );

  protected texts(): CardTexts {
    return {
      loadFailed: 'Impossible de charger les évènements',
      created: 'Évènement créé',
      updated: 'Évènement mis à jour',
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
    const body = new EventRequest({ name: form.name.trim(), emoji: form.emoji.trim() });
    return editing ? this.client.update_event(editing.id, body) : this.client.create_event(body);
  }

  protected override onLoaded(items: EventResponse[]): void {
    this.store.events.set(items);
  }
}
