import {
  Component,
  computed,
  effect,
  inject,
  input,
  linkedSignal,
  model,
  output,
  signal,
  untracked,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { SelectModule } from 'primeng/select';
import { forkJoin } from 'rxjs';

import {
  DepartmentResponse,
  EventTemplateResponse,
  EventTemplatesClient,
  MissionPlanRequest,
  MissionTemplateLineDto,
  OccurrenceResponse,
  PlanningClient,
  PlanningResponse,
  TaskRequest,
  TaskResponse,
  TasksClient,
  TaskTemplateLineDto,
  TemplateItemsRequest,
  TemplateItemsResponse,
} from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { toApiDate } from '../../core/utils/dates';
import { BackClosesDialogDirective } from '../../shared/directives/back-closes-dialog.directive';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import { canEdit, longDate, missionTime } from '../planning/planning-model';
import { dueLabel } from '../tasks/task-model';
import { dayFor, daysBeforeLabel } from './day-offset';
import { missionDetails, shiftsOf } from './mission-template-model';

/** What a line of the list becomes in the edition. */
interface PreviewRow {
  title: string;
  /** « samedi 31 octobre (Jour J) » */
  when: string;
  isPast: boolean;
  department?: DepartmentResponse;
  /** Whatever else is worth reading before adding it. */
  details: string[];
  note?: string;
  /** The edition already has it. */
  exists: boolean;
  /** How many missions it makes, once cut into shifts; 1 for a task. */
  count: number;
  /** What to send. */
  task?: TaskRequest;
  mission?: MissionPlanRequest;
}

/** Adds a prepared list to an edition, after showing what each of its lines becomes there. */
@Component({
  selector: 'app-add-template-dialog',
  imports: [
    FormsModule,
    RouterLink,
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    ButtonModule,
    CheckboxModule,
    DialogModule,
    ProgressSpinnerModule,
    SelectModule,
  ],
  templateUrl: './add-template-dialog.component.html',
})
export class AddTemplateDialogComponent {
  private readonly store = inject(ReferenceDataStore);
  private readonly templatesClient = inject(EventTemplatesClient);
  private readonly planningClient = inject(PlanningClient);
  private readonly tasksClient = inject(TasksClient);
  private readonly messageService = inject(MessageService);

  readonly visible = model.required<boolean>();
  readonly occurrence = input.required<OccurrenceResponse>();
  readonly added = output<TemplateItemsResponse>();

  /** Null while they load. */
  readonly templates = signal<EventTemplateResponse[] | null>(null);
  readonly template = signal<EventTemplateResponse | null>(null);
  readonly saving = signal(false);
  private readonly planning = signal<PlanningResponse | null>(null);
  private readonly tasks = signal<TaskResponse[]>([]);
  private readonly today = new Date();

  readonly editsAll = computed(() => canEdit(this.planning()));
  /** The tasks, then the missions. Chiefs are only offered what is for their pôles. */
  readonly rows = computed<PreviewRow[]>(() => {
    const isEditable = (line: { department_id?: number }) =>
      canEdit(this.planning(), line.department_id);
    const { tasks = [], missions = [] } = this.template() ?? {};
    return [
      ...tasks.filter(isEditable).map((line) => this.taskRow(line)),
      ...missions.filter(isEditable).map((line) => this.missionRow(line)),
    ];
  });
  readonly hasHidden = computed(() => {
    const template = this.template();
    return !!template && this.rows().length < template.tasks.length + template.missions.length;
  });
  /** What the edition already has is not added twice, unless asked for. */
  readonly checked = linkedSignal(
    () => new Set(this.rows().flatMap((row, index) => (row.exists ? [] : [index]))),
  );
  private readonly chosen = computed(() =>
    this.rows().filter((_, index) => this.checked().has(index)),
  );
  readonly addLabel = computed(() => {
    const total = (rows: PreviewRow[]) => rows.reduce((sum, row) => sum + row.count, 0);
    const chosen = this.chosen();
    const label = countLabel(
      total(chosen.filter((row) => row.task)),
      total(chosen.filter((row) => row.mission)),
    );
    return label ? `Ajouter ${label}` : 'Ajouter';
  });

  constructor() {
    effect(() => {
      if (this.visible()) untracked(() => this.load());
    });
  }

  private load(): void {
    const id = this.occurrence().id;
    this.templates.set(null);
    this.template.set(null);
    forkJoin([
      this.templatesClient.get_event_templates(),
      this.planningClient.get_planning(id),
      this.tasksClient.get_tasks(id),
    ]).subscribe({
      next: ([templates, planning, list]) => {
        this.planning.set(planning);
        this.tasks.set(list.tasks);
        const usable = templates.filter((item) => item.tasks.length || item.missions.length);
        this.templates.set(usable);
        if (usable.length === 1) this.template.set(usable[0]);
      },
      error: (error) => {
        this.visible.set(false);
        this.error(error);
      },
    });
  }

  private taskRow(line: TaskTemplateLineDto): PreviewRow {
    const due = this.dayOf(line);
    return {
      ...this.commonRow(line, due),
      when: due ? `${dueLabel(due, this.today)} (${daysBeforeLabel(line.days_before!)})` : '',
      details: [],
      exists: this.tasks().some((task) => isSameLine(task, line)),
      count: 1,
      task: new TaskRequest({
        title: line.title,
        department_id: line.department_id,
        due,
        note: line.note,
      }),
    };
  }

  private missionRow(line: MissionTemplateLineDto): PreviewRow {
    const day = this.dayOf(line);
    const date = day ? `${longDate(day)} (${daysBeforeLabel(line.days_before!)})` : '';
    return {
      ...this.commonRow(line, day),
      when: [date, missionTime(line)].filter(Boolean).join(', '),
      details: missionDetails(line),
      exists: !!this.planning()?.missions.some(
        (mission) => isSameLine(mission, line) && (!mission.day || !day || mission.day === day),
      ),
      count: shiftsOf(line.start, line.end, line.every_minutes)?.count ?? 1,
      mission: new MissionPlanRequest({
        title: line.title,
        department_id: line.department_id,
        day,
        start: line.start,
        end: line.end,
        every_minutes: line.every_minutes,
        place: line.place,
        people_needed: line.people_needed,
        note: line.note,
      }),
    };
  }

  private commonRow(line: TaskTemplateLineDto | MissionTemplateLineDto, day: string | undefined) {
    return {
      title: line.title,
      isPast: !!day && day < toApiDate(this.today),
      department: this.store.departmentsById().get(line.department_id ?? 0),
      note: line.note,
    };
  }

  private dayOf(line: { days_before?: number }): string | undefined {
    if (line.days_before == null) return undefined;
    return toApiDate(dayFor(this.occurrence().date, line.days_before));
  }

  toggle(index: number, isChecked: boolean): void {
    this.checked.update((checked) => {
      const next = new Set(checked);
      if (isChecked) next.add(index);
      else next.delete(index);
      return next;
    });
  }

  toggleAll(): void {
    const all = this.checked().size < this.rows().length;
    this.checked.set(new Set(all ? this.rows().keys() : []));
  }

  add(): void {
    const chosen = this.chosen();
    if (!chosen.length || this.saving()) return;
    const body = new TemplateItemsRequest({
      tasks: chosen.flatMap((row) => row.task ?? []),
      missions: chosen.flatMap((row) => row.mission ?? []),
    });
    this.saving.set(true);
    this.planningClient.add_template_items(this.occurrence().id, body).subscribe({
      next: (created) => {
        this.saving.set(false);
        this.visible.set(false);
        const { tasks, missions } = created;
        const isOne = tasks.length + missions.length === 1;
        const summary = `${countLabel(tasks.length, missions.length)} ajoutée${isOne ? '' : 's'}`;
        this.messageService.add({ severity: 'success', summary, life: 3000 });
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

/** « 2 tâches et 8 missions »; empty when there is nothing. */
export function countLabel(tasks: number, missions: number): string {
  const count = (value: number, noun: string) =>
    value ? [`${value} ${noun}${value > 1 ? 's' : ''}`] : [];
  return [...count(tasks, 'tâche'), ...count(missions, 'mission')].join(' et ');
}

interface Named {
  title: string;
  department_id?: number;
}

/** « Courses » for the bar is not « Courses » for the décor, but may be the one no pôle was given to. */
function isSameLine(existing: Named, line: Named): boolean {
  const sameTitle = existing.title.localeCompare(line.title, 'fr', { sensitivity: 'base' }) === 0;
  const oneHasNone = existing.department_id == null || line.department_id == null;
  return sameTitle && (oneHasNone || existing.department_id === line.department_id);
}
