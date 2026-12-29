import { Component, computed, inject, input, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { ProgressSpinnerModule } from 'primeng/progressspinner';

import {
  MyMissionsResponse,
  MyTaskResponse,
  MyTasksResponse,
  Permission,
  PlanningClient,
  TaskDoneRequest,
  TasksClient,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { MyExpensesComponent } from '../my-expenses/my-expenses.component';
import { UndoTickComponent } from '../tasks/undo-tick.component';
import { HomeOverviewComponent } from './home-overview.component';
import { MyTodoComponent, TaskTick } from './my-todo.component';

interface HomeTab {
  id: 'overview' | 'todo' | 'expenses';
  name: string;
  icon: string;
}

/**
 * What concerns the user, in every edition. Laid out like « Gérer un évènement », with one
 * difference: on phones all the tabs fit without scrolling, so keep them few and their names short.
 */
@Component({
  selector: 'app-home',
  imports: [
    RouterLink,
    ButtonModule,
    ProgressSpinnerModule,
    PageFrameComponent,
    HomeOverviewComponent,
    MyExpensesComponent,
    MyTodoComponent,
    UndoTickComponent,
  ],
  templateUrl: './home.component.html',
  styleUrl: './home.component.scss',
})
export class HomeComponent implements OnInit {
  private readonly authService = inject(AuthService);
  private readonly client = inject(PlanningClient);
  private readonly tasksClient = inject(TasksClient);
  private readonly messageService = inject(MessageService);
  readonly store = inject(ReferenceDataStore);

  /** Query parameter. */
  readonly tab = input<string>();

  readonly missions = signal<MyMissionsResponse | null>(null);
  readonly missionsLoading = signal(false);
  /** Shared by the overview and the tab: both can tick. */
  readonly tasks = signal<MyTasksResponse | null>(null);
  readonly tasksLoading = signal(false);
  /** Only the first time: a list that is loaded again stays on screen. */
  readonly todoLoading = computed(
    () =>
      (this.missionsLoading() && !this.missions()) ||
      (this.tasksLoading() && !this.tasks()) ||
      !this.store.loaded(),
  );
  readonly justDone = signal<MyTaskResponse | null>(null);

  readonly tabs = computed<HomeTab[]>(() => {
    const sections: HomeTab[] = [];
    if (this.authService.can(Permission.Read_events)) {
      sections.push({ id: 'todo', name: 'À faire', icon: 'pi pi-check-square' });
    }
    if (this.authService.can(Permission.Submit_expenses)) {
      sections.push({ id: 'expenses', name: 'Dépenses', icon: 'pi pi-euro' });
    }
    // A summary of a single section would only be in the way.
    if (sections.length < 2) return sections;
    return [{ id: 'overview', name: 'Aperçu', icon: 'pi pi-home' }, ...sections];
  });
  readonly tabId = computed(
    () => (this.tabs().find((item) => item.id === this.tab()) ?? this.tabs()[0])?.id,
  );

  ngOnInit(): void {
    this.store.load();
    if (!this.authService.can(Permission.Read_events)) return;
    this.loadMissions();
    this.loadTasks();
  }

  private loadMissions(): void {
    this.missionsLoading.set(true);
    this.client.get_my_missions().subscribe({
      next: (missions) => {
        this.missions.set(missions);
        this.missionsLoading.set(false);
      },
      error: (error) => {
        this.missionsLoading.set(false);
        this.error(error);
      },
    });
  }

  private loadTasks(): void {
    this.tasksLoading.set(true);
    this.tasksClient.get_my_tasks().subscribe({
      next: (tasks) => {
        this.tasks.set(tasks);
        this.tasksLoading.set(false);
      },
      error: (error) => {
        this.tasksLoading.set(false);
        this.error(error);
      },
    });
  }

  tick({ task, isDone }: TaskTick): void {
    this.justDone.set(null);
    this.tasksClient.set_task_done(task.id, new TaskDoneRequest({ is_done: isDone })).subscribe({
      next: (answer) => {
        const updated = new MyTaskResponse({ ...task, ...answer });
        this.changeTasks((item) => (item.id === updated.id ? updated : item));
        if (isDone) this.justDone.set(updated);
      },
      error: (error) => {
        this.error(error);
        // Lines are tracked by object: a new one unticks the box that could not be saved.
        this.changeTasks((item) => new MyTaskResponse({ ...item }));
        this.loadTasks(); // it may have been given to someone else
      },
    });
  }

  private changeTasks(change: (task: MyTaskResponse) => MyTaskResponse): void {
    this.tasks.update(
      (mine) => mine && new MyTasksResponse({ ...mine, tasks: mine.tasks.map(change) }),
    );
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
