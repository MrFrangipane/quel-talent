import { DatePipe, NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, input, numberAttribute, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { ProgressSpinnerModule } from 'primeng/progressspinner';

import {
  MissionResponse,
  PlanningClient,
  TaskResponse,
  TasksClient,
} from '../../../core/api/api-client';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { fromApiDate } from '../../../core/utils/dates';
import { PageFrameComponent } from '../../../shared/components/page-frame.component';
import { openTasks } from '../../tasks/task-model';
import {
  isUnderstaffed,
  longDate,
  missionTime,
  nightOf,
  planningDays,
  planningPeople,
  startsAtNight,
} from '../planning-model';

/** The planning on paper (A4), or as the PDF the browser makes of it. Must read well in black and white. */
@Component({
  selector: 'app-planning-print',
  imports: [
    DatePipe,
    NgTemplateOutlet,
    RouterLink,
    ButtonModule,
    ProgressSpinnerModule,
    PageFrameComponent,
  ],
  templateUrl: './planning-print.component.html',
  styleUrl: './planning-print.component.scss',
})
export class PlanningPrintComponent implements OnInit {
  readonly store = inject(ReferenceDataStore);
  private readonly client = inject(PlanningClient);
  private readonly tasksClient = inject(TasksClient);
  private readonly messageService = inject(MessageService);

  /** Route parameter. */
  readonly occurrenceId = input.required({ transform: numberAttribute });

  readonly layouts = [
    { id: 'moments', name: 'Par moment' },
    { id: 'people', name: 'Par personne' },
  ] as const;
  readonly layout = signal<'moments' | 'people'>('moments');
  readonly loading = signal(true);
  readonly missions = signal<MissionResponse[]>([]);
  /** Those left to do, by due date. */
  readonly tasks = signal<TaskResponse[]>([]);
  readonly today = new Date();

  readonly occurrence = computed(() => this.store.occurrencesById().get(this.occurrenceId()));
  readonly days = computed(() => planningDays(this.missions(), this.occurrence()?.date ?? ''));
  readonly people = computed(() => planningPeople(this.missions(), this.tasks()));
  readonly unassignedTasks = computed(() => this.tasks().filter((task) => !task.assignee));
  readonly gaps = computed(() => this.missions().filter(isUnderstaffed));
  readonly gapLines = computed(() =>
    this.gaps().map((mission) => ({
      mission,
      missing: `${mission.assignments.length} sur ${mission.people_needed}`,
    })),
  );

  readonly isUnderstaffed = isUnderstaffed;
  readonly longDate = longDate;
  readonly missionTime = missionTime;

  ngOnInit(): void {
    this.store.load();
    forkJoin({
      planning: this.client.get_planning(this.occurrenceId()),
      list: this.tasksClient.get_tasks(this.occurrenceId()),
    }).subscribe({
      next: ({ planning, list }) => {
        this.missions.set(planning.missions);
        this.tasks.set(openTasks(list.tasks));
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }

  /** « Technique · Le 211 » */
  details(mission: {
    department_id?: number;
    place?: string;
  }): { icon?: string; text: string } | null {
    const department = this.store.departmentsById().get(mission.department_id ?? 0);
    const text = [department?.name, mission.place].filter(Boolean).join(' · ');
    return text ? { icon: department?.icon, text } : null;
  }

  /** Out of its day's list, a mission of the small hours must say which night it is in. */
  dayLabel(mission: MissionResponse): string {
    if (!mission.day) return '';
    const isNight = !!mission.start && startsAtNight(mission.start);
    return isNight ? nightOf(fromApiDate(mission.day)) : longDate(mission.day);
  }

  print(): void {
    window.print();
  }
}
