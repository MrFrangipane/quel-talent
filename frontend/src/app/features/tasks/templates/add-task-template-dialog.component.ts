import {
  Component,
  computed,
  effect,
  inject,
  input,
  model,
  output,
  signal,
  untracked,
} from '@angular/core';
import { MessageService } from 'primeng/api';

import {
  TaskBatchRequest,
  TaskListResponse,
  TaskRequest,
  TaskResponse,
  TasksClient,
  OccurrenceResponse,
  TaskTemplateLineDto,
  TaskTemplateResponse,
  TaskTemplatesClient,
} from '../../../core/api/api-client';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { toApiDate } from '../../../core/utils/dates';
import {
  AddTemplateDialogComponent,
  isSameLine,
  PreviewRow,
} from '../../templates/add-template-dialog.component';
import { dayFor, daysBeforeLabel } from '../../templates/day-offset';
import { canEdit } from '../../planning/planning-model';
import { dueLabel } from '../task-model';

/** Adds a prepared list to an edition, after showing what each task becomes there. */
@Component({
  selector: 'app-add-task-template-dialog',
  imports: [AddTemplateDialogComponent],
  template: `
    <app-add-template-dialog
      [(visible)]="visible"
      [templates]="templates()"
      [(template)]="template"
      [rows]="rows()"
      noun="tâche"
      [editsAll]="editsAll()"
      [saving]="saving()"
      (add)="add($event)"
    />
  `,
})
export class AddTaskTemplateDialogComponent {
  private readonly store = inject(ReferenceDataStore);
  private readonly templatesClient = inject(TaskTemplatesClient);
  private readonly client = inject(TasksClient);
  private readonly messageService = inject(MessageService);

  readonly visible = model.required<boolean>();
  readonly occurrence = input.required<OccurrenceResponse>();
  readonly list = input.required<TaskListResponse>();
  readonly added = output<TaskResponse[]>();

  /** Null while they load. */
  readonly templates = signal<TaskTemplateResponse[] | null>(null);
  readonly template = signal<TaskTemplateResponse | null>(null);
  readonly saving = signal(false);
  private readonly today = new Date();

  readonly editsAll = computed(() => canEdit(this.list()));
  private readonly lines = computed(() =>
    (this.template()?.lines ?? []).filter((line) => canEdit(this.list(), line.department_id)),
  );
  readonly rows = computed(() => this.lines().map((line) => this.toRow(line)));

  constructor() {
    effect(() => {
      if (this.visible()) untracked(() => this.load());
    });
  }

  private load(): void {
    this.templates.set(null);
    this.template.set(null);
    this.templatesClient.get_task_templates().subscribe({
      next: (templates) => {
        const usable = templates.filter((template) => template.lines.length);
        this.templates.set(usable);
        if (usable.length === 1) this.template.set(usable[0]);
      },
      error: (error) => {
        this.visible.set(false);
        this.error(error);
      },
    });
  }

  private dayOf(line: TaskTemplateLineDto): string | undefined {
    if (line.days_before == null) return undefined;
    return toApiDate(dayFor(this.occurrence().date, line.days_before));
  }

  private toRow(line: TaskTemplateLineDto): PreviewRow {
    const due = this.dayOf(line);
    return {
      title: line.title,
      when: due ? `${dueLabel(due, this.today)} (${daysBeforeLabel(line.days_before!)})` : '',
      isPast: !!due && due < toApiDate(this.today),
      department: this.store.departmentsById().get(line.department_id ?? 0),
      note: line.note,
      exists: this.list().tasks.some((task) => isSameLine(task, line)),
      count: 1,
    };
  }

  add(checked: Set<number>): void {
    const tasks = this.lines()
      .filter((_, index) => checked.has(index))
      .map(
        (line) =>
          new TaskRequest({
            title: line.title,
            department_id: line.department_id,
            due: this.dayOf(line),
            note: line.note,
          }),
      );
    if (!tasks.length || this.saving()) return;
    this.saving.set(true);
    this.client.create_tasks(this.occurrence().id, new TaskBatchRequest({ tasks })).subscribe({
      next: (created) => {
        this.saving.set(false);
        this.visible.set(false);
        this.added.emit(created);
      },
      error: (error) => {
        this.saving.set(false);
        this.error(error);
      },
    });
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
