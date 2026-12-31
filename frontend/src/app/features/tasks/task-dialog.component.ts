import { Component, computed, effect, inject, input, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TextareaModule } from 'primeng/textarea';

import {
  DepartmentResponse,
  EditionResponse,
  TaskRequest,
  TaskResponse,
  TasksClient,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { confirmDelete } from '../../core/utils/confirm';
import { fromApiDate, toApiDate } from '../../core/utils/dates';
import { dayAt, daysBeforeOf, DUE_SHORTCUTS } from '../../core/utils/day-offset';
import { DayOffsetFieldComponent } from '../../shared/components/day-offset-field.component';
import { EmojiSelectComponent } from '../../shared/components/emoji-select.component';
import { DialogDirective } from '../../shared/directives/dialog.directive';
import { DialogFooterComponent } from '../../shared/components/dialog-footer.component';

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
    DialogFooterComponent,
    FormsModule,
    DialogDirective,
    DayOffsetFieldComponent,
    DialogModule,
    InputTextModule,
    EmojiSelectComponent,
    TextareaModule,
  ],
  templateUrl: './task-dialog.component.html',
})
export class TaskDialogComponent {
  private readonly client = inject(TasksClient);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);

  readonly task = model.required<TaskResponse | null>();
  readonly edition = input.required<EditionResponse>();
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
  readonly editionDate = computed(() => fromApiDate(this.edition().date));
  readonly shortcuts = DUE_SHORTCUTS;
  readonly daysBefore = computed(() => {
    const { due } = this.form();
    return due && daysBeforeOf(this.editionDate(), due);
  });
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

  setDaysBefore(days: number | null): void {
    this.update('due', days === null ? null : dayAt(this.editionDate(), days));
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
    confirmDelete(this.confirmationService, {
      header: 'Supprimer la tâche',
      message: `Supprimer « ${task.title} » ?`,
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
    this.messages.error(error);
  }
}
