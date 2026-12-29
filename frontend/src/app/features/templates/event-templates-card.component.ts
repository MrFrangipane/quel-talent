import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import { Observable } from 'rxjs';

import {
  EventTemplateRequest,
  EventTemplateResponse,
  EventTemplatesClient,
} from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { BackClosesDialogDirective } from '../../shared/directives/back-closes-dialog.directive';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import { CardTexts, EditableCard } from '../admin/components/shared/editable-card';
import { countLabel } from './add-template-dialog.component';
import { MissionTemplateLinesComponent } from './mission-template-lines.component';
import {
  missionLineError,
  MissionLineForm,
  toMissionLine,
  toMissionLineRequests,
} from './mission-template-model';
import { TaskTemplateLinesComponent } from './task-template-lines.component';
import { TaskLineForm, toTaskLine, toTaskLineRequests } from './task-template-model';

interface TemplateForm {
  name: string;
  tasks: TaskLineForm[];
  missions: MissionLineForm[];
}

/** The tasks and missions prepared for any edition. They are added to one from « Tâches » or « Planning ». */
@Component({
  selector: 'app-event-templates-card',
  imports: [
    FormsModule,
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    ButtonModule,
    CardModule,
    DialogModule,
    InputTextModule,
    TableModule,
    MissionTemplateLinesComponent,
    TaskTemplateLinesComponent,
  ],
  templateUrl: './event-templates-card.component.html',
})
export class EventTemplatesCardComponent extends EditableCard<EventTemplateResponse, TemplateForm> {
  private readonly client = inject(EventTemplatesClient);
  private readonly confirmationService = inject(ConfirmationService);

  private readonly initial = signal('');
  /** Changes each time the dialog opens: the editors of the lines start afresh. */
  readonly opening = signal(0);
  readonly changed = computed(() => JSON.stringify(this.form()) !== this.initial());
  readonly valid = computed(
    () => !!this.form().name.trim() && !this.form().missions.some((line) => missionLineError(line)),
  );

  constructor() {
    super();
    inject(ReferenceDataStore).load(); // the pôles
  }

  content(item: EventTemplateResponse): string {
    return countLabel(item.tasks.length, item.missions.length) || 'Vide';
  }

  protected texts(): CardTexts {
    return {
      loadFailed: 'Impossible de charger les listes',
      created: 'Liste créée',
      updated: 'Liste mise à jour',
      saveFailed: "Impossible d'enregistrer la liste",
    };
  }

  protected emptyForm(): TemplateForm {
    return { name: '', tasks: [], missions: [] };
  }

  protected toForm(item: EventTemplateResponse): TemplateForm {
    return {
      name: item.name,
      tasks: item.tasks.map(toTaskLine),
      missions: item.missions.map(toMissionLine),
    };
  }

  protected fetch(): Observable<EventTemplateResponse[]> {
    return this.client.get_event_templates();
  }

  protected send(
    form: TemplateForm,
    editing: EventTemplateResponse | null,
  ): Observable<EventTemplateResponse> {
    const body = new EventTemplateRequest({
      name: form.name,
      tasks: toTaskLineRequests(form.tasks),
      missions: toMissionLineRequests(form.missions),
    });
    return editing
      ? this.client.update_event_template(editing.id, body)
      : this.client.create_event_template(body);
  }

  override openNew(): void {
    super.openNew();
    this.onOpened();
  }

  override openEdit(item: EventTemplateResponse): void {
    super.openEdit(item);
    this.onOpened();
  }

  private onOpened(): void {
    this.initial.set(JSON.stringify(this.form()));
    this.opening.update((count) => count + 1);
  }

  confirmDelete(item: EventTemplateResponse): void {
    this.confirmationService.confirm({
      header: 'Supprimer la liste',
      message: `Supprimer « ${item.name} » ? Ce qui a déjà été ajouté à des évènements reste.`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () =>
        this.client.delete_event_template(item.id).subscribe({
          next: () => {
            this.toast('success', 'Liste supprimée');
            this.load();
          },
          error: (error) => this.toast('error', apiErrorMessage(error)),
        }),
    });
  }
}
