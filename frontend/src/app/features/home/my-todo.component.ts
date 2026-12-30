import { Component, computed, inject, input, output } from '@angular/core';

import { MyMissionsResponse, MyTaskResponse, MyTasksResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { doneTasks } from '../tasks/task-model';
import { TaskRowComponent } from '../tasks/task-row.component';
import { MyMissionCardComponent } from './my-mission-card.component';
import { NOT_LINKED, NOTHING, pastMissions, todoGroups, todoItems } from './todo';

export interface TaskTick {
  task: MyTaskResponse;
  isDone: boolean;
}

/** Every task and mission of the user, whatever the edition: when it is matters more than what kind it is. */
@Component({
  selector: 'app-my-todo',
  imports: [MyMissionCardComponent, TaskRowComponent],
  template: `
    <div class="flex flex-column gap-3">
      @for (group of groups(); track group.id) {
        <section class="flex flex-column gap-2">
          <h2 class="m-0 text-lg" [class.text-red-600]="group.id === 'late'">
            {{ group.name }}
            <span class="font-normal text-color-secondary">{{ group.items.length }}</span>
          </h2>
          @for (item of group.items; track item.task ?? item.key) {
            @if (item.task; as task) {
              <app-task-row
                [task]="task"
                [today]="now"
                [editionId]="task.edition_id"
                (tick)="tick.emit({ task, isDone: $event })"
              />
            } @else if (item.mission; as mission) {
              <app-my-mission-card [mission]="mission" [volunteerId]="volunteerId()" />
            }
          }
        </section>
      } @empty {
        @if (tasks() && missions()) {
          <p class="m-0 text-color-secondary">{{ emptyMessage() }}</p>
        }
      }
      @if (done().length) {
        <details>
          <summary class="cursor-pointer font-semibold">
            Tâches faites ({{ done().length }})
          </summary>
          <div class="flex flex-column gap-2 mt-2">
            @for (task of done(); track task) {
              <app-task-row
                [task]="task"
                [today]="now"
                [editionId]="task.edition_id"
                (tick)="tick.emit({ task, isDone: $event })"
              />
            }
          </div>
        </details>
      }
      @if (past().length) {
        <details>
          <summary class="cursor-pointer font-semibold">
            Missions passées ({{ past().length }})
          </summary>
          <div class="flex flex-column gap-2 mt-2">
            @for (mission of past(); track mission.id) {
              <app-my-mission-card [mission]="mission" [volunteerId]="volunteerId()" />
            }
          </div>
        </details>
      }
    </div>
  `,
})
export class MyTodoComponent {
  private readonly store = inject(ReferenceDataStore);

  /** Null when it could not be loaded: the other is shown all the same. */
  readonly tasks = input.required<MyTasksResponse | null>();
  readonly missions = input.required<MyMissionsResponse | null>();
  readonly tick = output<TaskTick>();
  readonly now = new Date();

  readonly volunteerId = computed(() => this.missions()?.volunteer_id ?? null);
  readonly groups = computed(() =>
    todoGroups(
      todoItems(this.tasks(), this.missions(), this.store.editionsById(), this.now),
      this.now,
    ),
  );
  readonly done = computed(() => doneTasks(this.tasks()?.tasks ?? []));
  readonly past = computed(() =>
    pastMissions(this.missions()?.missions ?? [], this.store.editionsById(), this.now),
  );
  readonly emptyMessage = computed(() => {
    if (this.tasks()?.is_linked === false) return NOT_LINKED;
    return this.done().length || this.past().length ? 'Tout est fait.' : NOTHING;
  });
}
