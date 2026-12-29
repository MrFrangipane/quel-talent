import { Component, inject } from '@angular/core';
import { Observable } from 'rxjs';

import {
  TaskTemplateLineDto,
  TaskTemplateRequest,
  TaskTemplateResponse,
  TaskTemplatesClient,
} from '../../../core/api/api-client';
import { TemplateForm, TemplatesCard } from '../../templates/templates-card';
import { TemplatesCardViewComponent } from '../../templates/templates-card-view.component';
import { TaskTemplateLinesComponent } from './task-template-lines.component';
import { newTaskLine, TaskLineForm, toTaskLine, toTaskLineRequests } from './task-template-model';

/** The lists of tasks prepared for any edition. They are added to one from its « Tâches » tab. */
@Component({
  selector: 'app-task-templates-card',
  imports: [TemplatesCardViewComponent, TaskTemplateLinesComponent],
  template: `
    <app-templates-card-view
      [card]="this"
      title="Listes de tâches"
      intro="Des tâches préparées une fois, à ajouter à un évènement depuis son onglet Tâches."
      linesLabel="Tâches"
      namePlaceholder="Communication"
    >
      <ng-template>
        <app-task-template-lines
          [lines]="form().lines"
          (linesChange)="updateForm('lines', $event)"
        />
      </ng-template>
    </app-templates-card-view>
  `,
})
export class TaskTemplatesCardComponent extends TemplatesCard<TaskTemplateResponse, TaskLineForm> {
  private readonly client = inject(TaskTemplatesClient);
  protected readonly kept = 'Les tâches déjà ajoutées à des évènements restent.';

  protected emptyLine(): TaskLineForm {
    return newTaskLine();
  }

  protected toLine(line: TaskTemplateLineDto): TaskLineForm {
    return toTaskLine(line);
  }

  protected fetch(): Observable<TaskTemplateResponse[]> {
    return this.client.get_task_templates();
  }

  protected send(
    form: TemplateForm<TaskLineForm>,
    editing: TaskTemplateResponse | null,
  ): Observable<TaskTemplateResponse> {
    const body = new TaskTemplateRequest({
      name: form.name,
      lines: toTaskLineRequests(form.lines),
    });
    return editing
      ? this.client.update_task_template(editing.id, body)
      : this.client.create_task_template(body);
  }

  protected delete(id: number): Observable<void> {
    return this.client.delete_task_template(id);
  }
}
