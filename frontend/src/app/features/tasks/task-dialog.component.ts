import { Component, computed, effect, inject, input, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DatePickerModule } from 'primeng/datepicker';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TextareaModule } from 'primeng/textarea';

import {
  DepartmentResponse,
  OccurrenceResponse,
  TaskRequest,
  TaskResponse,
  TasksClient,
} from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';
import { fromApiDate, toApiDate } from '../../core/utils/dates';
import { IconSelectComponent } from '../../shared/components/icon-select.component';
import { BackClosesDialogDirective } from '../../shared/directives/back-closes-dialog.directive';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import { dueShortcuts } from './task-model';

interface TaskForm {
  title: string;
  departmentId: number | null;
  due: Date | null;
  note: string;
}

const EMPTY_FORM: TaskForm = { title: '', departmentId: null, due: null, note: '' };

/** Edits or deletes a task. Open while `task` is set; who is in charge is chosen in the list. */
@Component({
  selector: 'app-task-dialog',
  imports: [
    FormsModule,
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    ButtonModule,
    DatePickerModule,
    DialogModule,
    InputTextModule,
    IconSelectComponent,
    TextareaModule,
  ],
  templateUrl: './task-dialog.component.html',
})
export class TaskDialogComponent {
  private readonly client = inject(TasksClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);

  readonly task = model.required<TaskResponse | null>();
  readonly occurrence = input.required<OccurrenceResponse>();
  /** Those the user may put the task in. */
  readonly departments = input.required<DepartmentResponse[]>();
  /** Chiefs always choose one of their departments. */
  readonly departmentRequired = input(false);
  readonly saved = output<TaskResponse>();
  readonly deleted = output<number>();

  readonly form = signal<TaskForm>(EMPTY_FORM);
  private readonly initial = signal('');
  readonly saving = signal(false);

  readonly changed = computed(() => JSON.stringify(this.form()) !== this.initial());
  readonly occurrenceDate = computed(() => fromApiDate(this.occurrence().date));
  readonly shortcuts = computed(() =>
    dueShortcuts(this.occurrence().date).map((item) => ({
      ...item,
      chosen: this.form().due?.getTime() === item.date.getTime(),
    })),
  );
  readonly valid = computed(
    () =>
      !!this.form().title.trim() &&
      (!this.departmentRequired() || this.form().departmentId !== null),
  );

  constructor() {
    effect(() => {
      const task = this.task();
      if (!task) return;
      const form: TaskForm = {
        title: task.title,
        departmentId: task.department_id ?? null,
        due: task.due ? fromApiDate(task.due) : null,
        note: task.note,
      };
      this.form.set(form);
      this.initial.set(JSON.stringify(form));
    });
  }

  update<K extends keyof TaskForm>(field: K, value: TaskForm[K]): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }

  save(): void {
    const task = this.task();
    if (!task || !this.valid() || this.saving()) return;
    const form = this.form();
    const body = new TaskRequest({
      title: form.title,
      department_id: form.departmentId ?? undefined,
      due: form.due ? toApiDate(form.due) : undefined,
      note: form.note,
    });
    this.saving.set(true);
    this.client.update_task(task.id, body).subscribe({
      next: (updated) => {
        this.close();
        this.saved.emit(updated);
      },
      error: (error) => this.failed(error),
    });
  }

  remove(): void {
    const task = this.task();
    if (!task) return;
    this.confirmationService.confirm({
      header: 'Supprimer la tâche',
      message: `Supprimer « ${task.title} » ?`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () => {
        this.saving.set(true);
        this.client.delete_task(task.id).subscribe({
          next: () => {
            this.close();
            this.deleted.emit(task.id);
          },
          error: (error) => this.failed(error),
        });
      },
    });
  }

  private close(): void {
    this.saving.set(false);
    this.task.set(null);
  }

  private failed(error: unknown): void {
    this.saving.set(false);
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
