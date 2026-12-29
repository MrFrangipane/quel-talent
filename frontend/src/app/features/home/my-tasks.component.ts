import { Component, computed, input, output } from '@angular/core';

import { MyTaskResponse, MyTasksResponse } from '../../core/api/api-client';
import { doneTasks, taskGroups } from '../tasks/task-model';
import { TaskRowComponent } from '../tasks/task-row.component';

export interface TaskTick {
  task: MyTaskResponse;
  isDone: boolean;
}

/** Every task the user is in charge of, whatever the edition: what is urgent matters more than for what. */
@Component({
  selector: 'app-my-tasks',
  imports: [TaskRowComponent],
  template: `
    <div class="flex flex-column gap-3">
      @for (group of groups(); track group.id) {
        <section class="flex flex-column gap-2">
          <h2 class="m-0 text-lg" [class.text-red-600]="group.id === 'late'">
            {{ group.name }}
            <span class="font-normal text-color-secondary">{{ group.tasks.length }}</span>
          </h2>
          @for (task of group.tasks; track task) {
            <app-task-row
              [task]="task"
              [today]="today"
              [editionId]="task.occurrence_id"
              (tick)="tick.emit({ task, isDone: $event })"
            />
          }
        </section>
      } @empty {
        <p class="m-0 text-color-secondary">{{ emptyMessage() }}</p>
      }
      @if (done().length) {
        <details>
          <summary class="cursor-pointer font-semibold">Faites ({{ done().length }})</summary>
          <div class="flex flex-column gap-2 mt-2">
            @for (task of done(); track task) {
              <app-task-row
                [task]="task"
                [today]="today"
                [editionId]="task.occurrence_id"
                (tick)="tick.emit({ task, isDone: $event })"
              />
            }
          </div>
        </details>
      }
    </div>
  `,
})
export class MyTasksComponent {
  readonly mine = input.required<MyTasksResponse>();
  readonly tick = output<TaskTick>();
  readonly today = new Date();

  readonly groups = computed(() => taskGroups(this.mine().tasks, this.today));
  readonly done = computed(() => doneTasks(this.mine().tasks));
  readonly emptyMessage = computed(() => {
    if (!this.mine().is_linked) {
      return "Aucune tâche pour l'instant. Si c'est une erreur, demandez à un organisateur de relier votre compte.";
    }
    return this.done().length ? 'Tout est fait.' : "Aucune tâche pour l'instant.";
  });
}
