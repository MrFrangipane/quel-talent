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
  MissionBatchItem,
  MissionBatchRequest,
  MissionResponse,
  PlanningClient,
  PlanningResponse,
  OccurrenceResponse,
  MissionTemplateLineDto,
  MissionTemplateResponse,
  MissionTemplatesClient,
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
import { canEdit, longDate, missionTime } from '../planning-model';
import { missionDetails, shiftsOf } from './mission-template-model';

/** Adds a prepared list to an edition, after showing what each mission becomes there. */
@Component({
  selector: 'app-add-mission-template-dialog',
  imports: [AddTemplateDialogComponent],
  template: `
    <app-add-template-dialog
      [(visible)]="visible"
      [templates]="templates()"
      [(template)]="template"
      [rows]="rows()"
      noun="mission"
      [editsAll]="editsAll()"
      [saving]="saving()"
      (add)="add($event)"
    />
  `,
})
export class AddMissionTemplateDialogComponent {
  private readonly store = inject(ReferenceDataStore);
  private readonly templatesClient = inject(MissionTemplatesClient);
  private readonly client = inject(PlanningClient);
  private readonly messageService = inject(MessageService);

  readonly visible = model.required<boolean>();
  readonly occurrence = input.required<OccurrenceResponse>();
  readonly planning = input.required<PlanningResponse>();
  readonly added = output<MissionResponse[]>();

  /** Null while they load. */
  readonly templates = signal<MissionTemplateResponse[] | null>(null);
  readonly template = signal<MissionTemplateResponse | null>(null);
  readonly saving = signal(false);
  private readonly today = new Date();

  readonly editsAll = computed(() => canEdit(this.planning()));
  private readonly lines = computed(() =>
    (this.template()?.lines ?? []).filter((line) => canEdit(this.planning(), line.department_id)),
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
    this.templatesClient.get_mission_templates().subscribe({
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

  private dayOf(line: MissionTemplateLineDto): string | undefined {
    if (line.days_before == null) return undefined;
    return toApiDate(dayFor(this.occurrence().date, line.days_before));
  }

  private toRow(line: MissionTemplateLineDto): PreviewRow {
    const day = this.dayOf(line);
    const shifts = shiftsOf(line.start, line.end, line.every_minutes);
    const when = day ? [`${longDate(day)} (${daysBeforeLabel(line.days_before!)})`] : [];
    return {
      title: line.title,
      when: [...when, missionTime(line)].filter(Boolean).join(', '),
      isPast: !!day && day < toApiDate(this.today),
      department: this.store.departmentsById().get(line.department_id ?? 0),
      details: missionDetails(line),
      note: line.note,
      exists: this.planning().missions.some(
        (mission) => isSameLine(mission, line) && (!mission.day || !day || mission.day === day),
      ),
      count: shifts?.count ?? 1,
    };
  }

  add(checked: Set<number>): void {
    const missions = this.lines()
      .filter((_, index) => checked.has(index))
      .map(
        (line) =>
          new MissionBatchItem({
            title: line.title,
            department_id: line.department_id,
            day: this.dayOf(line),
            start: line.start,
            end: line.end,
            every_minutes: line.every_minutes,
            place: line.place,
            people_needed: line.people_needed,
            note: line.note,
          }),
      );
    if (!missions.length || this.saving()) return;
    this.saving.set(true);
    const body = new MissionBatchRequest({ missions });
    this.client.create_missions(this.occurrence().id, body).subscribe({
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
