import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MenuItem, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DatePickerModule } from 'primeng/datepicker';
import { InputTextModule } from 'primeng/inputtext';
import { Menu, MenuModule } from 'primeng/menu';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { Observable } from 'rxjs';

import {
  AssignRequest,
  OccurrenceResponse,
  TaskAssigneeRequest,
  TaskDoneRequest,
  TaskListResponse,
  TaskRequest,
  TaskResponse,
  TasksClient,
  VolunteerPoolResponse,
  VolunteersClient,
} from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { IconSelectComponent } from '../../shared/components/icon-select.component';
import { fromApiDate, toApiDate } from '../../core/utils/dates';
import { canEdit, PersonOption } from '../planning/planning-model';
import { TaskDialogComponent } from './task-dialog.component';
import { doneTasks, dueShortcuts, groupName, taskGroups } from './task-model';
import { TaskRowComponent } from './task-row.component';
import { AddTaskTemplateDialogComponent } from './templates/add-task-template-dialog.component';
import { UndoTickComponent } from './undo-tick.component';

/** What is to be done for an edition, and before when. Every member reads it; organizers and chiefs edit it. */
@Component({
  selector: 'app-tasks-widget',
  imports: [
    FormsModule,
    ButtonModule,
    DatePickerModule,
    InputTextModule,
    MenuModule,
    ProgressSpinnerModule,
    IconSelectComponent,
    AddTaskTemplateDialogComponent,
    TaskDialogComponent,
    TaskRowComponent,
    UndoTickComponent,
  ],
  templateUrl: './tasks-widget.component.html',
  styleUrl: './tasks-widget.component.scss',
})
export class TasksWidgetComponent {
  readonly store = inject(ReferenceDataStore);
  private readonly client = inject(TasksClient);
  private readonly volunteersClient = inject(VolunteersClient);
  private readonly messageService = inject(MessageService);

  readonly occurrence = input.required<OccurrenceResponse>();
  private readonly occurrenceId = computed(() => this.occurrence().id);

  readonly list = signal<TaskListResponse | null>(null);
  readonly loading = signal(false);
  readonly pool = signal<VolunteerPoolResponse | null>(null);
  readonly today = new Date();

  readonly departmentFilter = signal<number | null>(null);
  readonly onlyUnassigned = signal(false);
  /** The task whose search field is open. */
  readonly assigningId = signal<number | null>(null);
  readonly personMenu = signal<MenuItem[]>([]);
  readonly addingTemplate = signal(false);
  readonly edited = signal<TaskResponse | null>(null);
  readonly justDone = signal<TaskResponse | null>(null);

  readonly newTitle = signal('');
  readonly newDue = signal<Date | null>(null);
  readonly occurrenceDate = computed(() => fromApiDate(this.occurrence().date));
  readonly shortcuts = computed(() => dueShortcuts(this.occurrence().date));
  readonly chosenDepartment = signal<number | null>(null);
  /** Says where the new task went: its group may be out of sight. */
  readonly added = signal('');

  readonly tasks = computed(() => this.list()?.tasks ?? []);
  /** Only the departments that have tasks are worth filtering by. */
  readonly filterChoices = computed(() => {
    const used = new Set(this.tasks().map((task) => task.department_id));
    return this.store.departments().filter((department) => used.has(department.id));
  });
  private readonly departmentTasks = computed(() => {
    const department = this.departmentFilter();
    return this.tasks().filter((task) => !department || task.department_id === department);
  });
  readonly openCount = computed(() => this.departmentTasks().filter((t) => !t.done_at).length);
  readonly unassignedCount = computed(
    () => this.departmentTasks().filter((task) => !task.done_at && !task.assignee).length,
  );
  readonly groups = computed(() =>
    taskGroups(
      this.departmentTasks().filter((task) => !this.onlyUnassigned() || !task.assignee),
      this.today,
    ),
  );
  readonly done = computed(() => (this.onlyUnassigned() ? [] : doneTasks(this.departmentTasks())));

  readonly editableDepartments = computed(() =>
    this.store.departments().filter((item) => canEdit(this.list(), item.id)),
  );
  readonly canCreate = computed(
    () => canEdit(this.list()) || this.editableDepartments().length > 0,
  );
  /** A chief of several departments says which one a new task is for. */
  readonly choosesDepartment = computed(
    () => !canEdit(this.list()) && this.editableDepartments().length > 1,
  );
  /** Where a new task goes: the filtered department, or it would not show. */
  readonly newDepartmentId = computed(() => {
    const filter = this.departmentFilter();
    if (canEdit(this.list())) return filter;
    const mine = this.editableDepartments();
    return (
      [this.chosenDepartment(), filter].find((id) => mine.some((item) => item.id === id)) ??
      mine[0]?.id ??
      null
    );
  });

  constructor() {
    effect(() => {
      this.occurrenceId();
      untracked(() => {
        this.list.set(null);
        this.departmentFilter.set(null);
        this.onlyUnassigned.set(false);
        this.assigningId.set(null);
        this.justDone.set(null);
        this.added.set('');
        this.newDue.set(null);
        this.load();
      });
    });
  }

  load(): void {
    const occurrenceId = this.occurrenceId();
    this.loading.set(true);
    this.client.get_tasks(occurrenceId).subscribe({
      next: (list) => {
        if (occurrenceId !== this.occurrenceId()) return; // another edition was chosen since
        this.loading.set(false);
        this.list.set(list);
        if (this.canCreate() && !this.pool()) this.loadPool();
      },
      error: (error) => {
        if (occurrenceId !== this.occurrenceId()) return;
        this.loading.set(false);
        this.error(error);
      },
    });
  }

  private loadPool(): void {
    this.volunteersClient.get_volunteers().subscribe({
      next: (pool) => this.pool.set(pool),
      error: (error) => this.error(error),
    });
  }

  /** The fields are emptied at once, ready for the next one: a date left there would go unnoticed. */
  add(): void {
    const title = this.newTitle().trim();
    if (!title) return;
    const occurrenceId = this.occurrenceId();
    const department = this.newDepartmentId();
    const due = this.newDue();
    this.newTitle.set('');
    this.newDue.set(null);
    const body = new TaskRequest({
      title,
      department_id: department ?? undefined,
      due: due ? toApiDate(due) : undefined,
    });
    this.client.create_task(occurrenceId, body).subscribe({
      next: (task) => {
        if (occurrenceId !== this.occurrenceId()) return;
        this.changeTasks((tasks) => [...tasks, task]);
        const filter = this.departmentFilter();
        if (filter && filter !== task.department_id) this.departmentFilter.set(null);
        this.added.set(`« ${task.title} » ajoutée dans « ${groupName(task, this.today)} ».`);
      },
      error: (error) => {
        if (!this.newTitle()) {
          this.newTitle.set(title);
          this.newDue.set(due);
        }
        this.error(error);
      },
    });
  }

  /** From a prepared list: all are shown, whatever was filtered. */
  onTemplateAdded(added: TaskResponse[]): void {
    this.changeTasks((tasks) => [...tasks, ...added]);
    this.departmentFilter.set(null);
    this.added.set(added.length > 1 ? `${added.length} tâches ajoutées.` : '1 tâche ajoutée.');
  }

  tick(task: TaskResponse, isDone: boolean): void {
    this.justDone.set(null);
    this.run(
      this.client.set_task_done(task.id, new TaskDoneRequest({ is_done: isDone })),
      (updated) => {
        if (isDone) this.justDone.set(updated);
      },
    );
  }

  setAssigning(task: TaskResponse, open: boolean): void {
    if (open) this.assigningId.set(task.id);
    // Opening another one blurs this one: only its own field closes.
    else if (this.assigningId() === task.id) this.assigningId.set(null);
  }

  assign(task: TaskResponse, person: PersonOption | null): void {
    const assignee = person
      ? new AssignRequest({
          volunteer_id: person.volunteerId,
          user_id: person.userId,
          new_name: person.kind === 'new' ? person.name : undefined,
        })
      : undefined;
    this.setAssigning(task, false); // one person only: nobody else to add
    const body = new TaskAssigneeRequest({ assignee });
    this.run(this.client.set_task_assignee(task.id, body), () => {
      if (person && person.kind !== 'volunteer') this.loadPool();
    });
  }

  openPerson(menu: Menu, task: TaskResponse, event: Event): void {
    this.personMenu.set([
      {
        label: 'Changer de responsable',
        icon: 'pi pi-user-edit',
        command: () => this.setAssigning(task, true),
      },
      {
        label: 'Retirer',
        icon: 'pi pi-times',
        styleClass: 'menu-item-danger',
        command: () => this.assign(task, null),
      },
    ]);
    menu.toggle(event);
  }

  replace(updated: TaskResponse): void {
    this.changeTasks((tasks) => tasks.map((item) => (item.id === updated.id ? updated : item)));
    this.leaveEmptyFilter();
  }

  remove(id: number): void {
    this.changeTasks((tasks) => tasks.filter((item) => item.id !== id));
    this.leaveEmptyFilter();
  }

  /** A department without tasks is no longer offered as a filter. */
  private leaveEmptyFilter(): void {
    const filter = this.departmentFilter();
    if (filter && !this.filterChoices().some((item) => item.id === filter)) {
      this.departmentFilter.set(null);
    }
  }

  private changeTasks(change: (tasks: TaskResponse[]) => TaskResponse[]): void {
    this.list.update(
      (list) => list && new TaskListResponse({ ...list, tasks: change(list.tasks) }),
    );
  }

  /** Each change is saved at once, and answers with the task as it is now. */
  private run(request: Observable<TaskResponse>, done?: (task: TaskResponse) => void): void {
    request.subscribe({
      next: (updated) => {
        this.replace(updated);
        done?.(updated);
      },
      error: (error) => {
        this.error(error);
        // Lines are tracked by object: new ones untick the box that could not be saved.
        this.changeTasks((tasks) => tasks.map((task) => new TaskResponse({ ...task })));
        this.load(); // someone else may have changed it
      },
    });
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
