import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';

import { EventRequest, EventResponse, EventsClient } from '../../../../core/api/api-client';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { apiErrorMessage } from '../../../../core/utils/api-error';
import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';

interface EventForm {
  name: string;
  emoji: string;
}

@Component({
  selector: 'app-events-card',
  imports: [
    NoTouchAutofocusDirective,
    FormsModule,
    ButtonModule,
    CardModule,
    DialogModule,
    InputTextModule,
    TableModule,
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

    <p-dialog
      [header]="dialogHeader()"
      [modal]="true"
      [visible]="dialogVisible()"
      (visibleChange)="dialogVisible.set($event)"
      [style]="{ width: '26rem' }"
    >
      <div class="flex flex-column gap-3">
        <label class="flex flex-column gap-1">
          <span>Emoji</span>
          <input
            pInputText
            [ngModel]="form().emoji"
            (ngModelChange)="updateForm('emoji', $event)"
          />
        </label>
        <label class="flex flex-column gap-1">
          <span>Nom</span>
          <input pInputText [ngModel]="form().name" (ngModelChange)="updateForm('name', $event)" />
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
          [disabled]="!form().name.trim() || !form().emoji.trim()"
          (onClick)="save()"
        />
      </ng-template>
    </p-dialog>
  `,
})
export class EventsCardComponent implements OnInit {
  private readonly client = inject(EventsClient);
  private readonly store = inject(ReferenceDataStore);
  private readonly messageService = inject(MessageService);

  readonly items = signal<EventResponse[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly dialogVisible = signal(false);
  readonly editing = signal<EventResponse | null>(null);
  readonly form = signal<EventForm>({ name: '', emoji: '' });
  readonly dialogHeader = computed(() =>
    this.editing() ? "Modifier l'évènement" : 'Nouvel évènement',
  );

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.client.get_events().subscribe({
      next: (items) => {
        this.items.set(items);
        this.store.events.set(items);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast('error', apiErrorMessage(error, 'Impossible de charger les évènements'));
      },
    });
  }

  openNew(): void {
    this.editing.set(null);
    this.form.set({ name: '', emoji: '' });
    this.dialogVisible.set(true);
  }

  openEdit(item: EventResponse): void {
    this.editing.set(item);
    this.form.set({ name: item.name, emoji: item.emoji });
    this.dialogVisible.set(true);
  }

  updateForm<K extends keyof EventForm>(field: K, value: EventForm[K]): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }

  save(): void {
    const body = new EventRequest({
      name: this.form().name.trim(),
      emoji: this.form().emoji.trim(),
    });
    const editing = this.editing();
    this.saving.set(true);
    (editing
      ? this.client.update_event(editing.id, body)
      : this.client.create_event(body)
    ).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialogVisible.set(false);
        this.toast('success', editing ? 'Évènement mis à jour' : 'Évènement créé');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast('error', apiErrorMessage(error, "Impossible d'enregistrer l'évènement"));
      },
    });
  }

  private toast(severity: 'success' | 'error', summary: string): void {
    this.messageService.add({ severity, summary, life: 3000 });
  }
}
