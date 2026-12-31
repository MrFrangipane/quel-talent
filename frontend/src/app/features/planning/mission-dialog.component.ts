import { Component, computed, effect, inject, input, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { TextareaModule } from 'primeng/textarea';
import { Observable } from 'rxjs';

import {
  DepartmentResponse,
  IMissionRequest,
  MissionRequest,
  MissionResponse,
  MissionSeriesRequest,
  EditionResponse,
  PlanningClient,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { confirmDelete } from '../../core/utils/confirm';
import { fromApiDate, toApiDate } from '../../core/utils/dates';
import { dayAt, daysBeforeOf, MISSION_DAY_SHORTCUTS } from '../../core/utils/day-offset';
import { DayOffsetFieldComponent } from '../../shared/components/day-offset-field.component';
import { EmojiSelectComponent } from '../../shared/components/emoji-select.component';
import { DialogDirective } from '../../shared/directives/dialog.directive';
import {
  MAX_SERIES,
  MIN_SHIFT_MINUTES,
  nightHint,
  parseTime,
  seriesShifts,
} from './planning-model';
import { DialogFooterComponent } from '../../shared/components/dialog-footer.component';

interface MissionForm {
  title: string;
  departmentId: number | null;
  day: Date | null;
  /** As typed: see `parseTime`. */
  start: string;
  end: string;
  place: string;
  peopleNeeded: number | null;
  note: string;
  /** Creates one mission per shift, from the start to the end. */
  isSeries: boolean;
  everyMinutes: number | null;
}

const EMPTY_FORM: MissionForm = {
  title: '',
  departmentId: null,
  day: null,
  start: '',
  end: '',
  place: '',
  peopleNeeded: null,
  note: '',
  isSeries: false,
  everyMinutes: 60,
};

/** Creates a mission, or edits or deletes `mission`. */
@Component({
  selector: 'app-mission-dialog',
  imports: [
    DialogFooterComponent,
    FormsModule,
    DialogDirective,
    CheckboxModule,
    DayOffsetFieldComponent,
    DialogModule,
    InputNumberModule,
    InputTextModule,
    EmojiSelectComponent,
    TextareaModule,
  ],
  templateUrl: './mission-dialog.component.html',
})
export class MissionDialogComponent {
  private readonly client = inject(PlanningClient);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);

  readonly visible = model.required<boolean>();
  readonly edition = input.required<EditionResponse>();
  /** Null for a new one. */
  readonly mission = input<MissionResponse | null>(null);
  /** Those the user may put the mission in. */
  readonly departments = input.required<DepartmentResponse[]>();
  /** Chiefs always choose one of their departments. */
  readonly departmentRequired = input(false);
  readonly saved = output<void>();

  readonly form = signal<MissionForm>(EMPTY_FORM);
  private readonly initial = signal('');
  readonly saving = signal(false);

  readonly changed = computed(() => JSON.stringify(this.form()) !== this.initial());
  readonly hint = computed(() => {
    return nightHint(this.form().day, this.start() ?? '', this.end() ?? '');
  });
  /** `HH:MM`, empty, or null when what is typed is not a time. */
  readonly start = computed(() => parseTime(this.form().start));
  readonly end = computed(() => parseTime(this.form().end));
  /** The field being typed in: what is wrong with it is said once it is left. */
  readonly typing = signal<'start' | 'end' | null>(null);
  readonly timeError = computed(
    () =>
      (this.start() === null && this.typing() !== 'start') ||
      (!!this.start() && this.end() === null && this.typing() !== 'end'),
  );
  readonly editionDate = computed(() => fromApiDate(this.edition().date));
  readonly dayShortcuts = MISSION_DAY_SHORTCUTS;
  readonly daysBefore = computed(() => {
    const { day } = this.form();
    return day && daysBeforeOf(this.editionDate(), day);
  });
  readonly minShift = MIN_SHIFT_MINUTES;
  /** What the series will be; null while a field is missing. */
  readonly series = computed(() => {
    const [start, end, every] = [this.start(), this.end(), this.form().everyMinutes];
    if (!start || !end || !every || every < MIN_SHIFT_MINUTES) return null;
    return seriesShifts(start, end, every);
  });
  readonly seriesError = computed(() => {
    if (!this.start() || !this.end()) return 'Indiquez un début et une fin.';
    const series = this.series();
    if (!series) return `Indiquez une durée d'au moins ${MIN_SHIFT_MINUTES} minutes.`;
    return series.count > MAX_SERIES ? `Pas plus de ${MAX_SERIES} missions à la fois.` : '';
  });
  readonly seriesSummary = computed(() => {
    const series = this.series();
    if (!series) return '';
    const { count, lastMinutes } = series;
    const shorter = count > 1 && lastMinutes < (this.form().everyMinutes ?? 0);
    return (
      `${count} mission${count > 1 ? 's' : ''}` +
      (shorter ? `, la dernière de ${lastMinutes} minutes.` : '.')
    );
  });
  readonly saveLabel = computed(() => {
    const count = this.series()?.count ?? 0;
    if (!this.form().isSeries || this.seriesError() || count < 2) return 'Enregistrer';
    return `Créer ${count} missions`;
  });
  readonly valid = computed(() => {
    const form = this.form();
    return (
      !!form.title.trim() &&
      this.start() !== null &&
      (!this.start() || (!!form.day && this.end() !== null)) &&
      (!form.isSeries || !this.seriesError()) &&
      (!this.departmentRequired() || form.departmentId !== null)
    );
  });

  constructor() {
    effect(() => {
      if (!this.visible()) return;
      const mission = this.mission();
      const departments = this.departments();
      const form: MissionForm = mission
        ? {
            ...EMPTY_FORM,
            title: mission.title,
            departmentId: mission.department_id ?? null,
            day: mission.day ? fromApiDate(mission.day) : null,
            start: mission.start ?? '',
            end: mission.end ?? '',
            place: mission.place,
            peopleNeeded: mission.people_needed ?? null,
            note: mission.note,
          }
        : {
            ...EMPTY_FORM,
            departmentId:
              this.departmentRequired() && departments.length === 1 ? departments[0].id : null,
          };
      this.form.set(form);
      this.initial.set(JSON.stringify(form));
      this.typing.set(null);
    });
  }

  update<K extends keyof MissionForm>(field: K, value: MissionForm[K]): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }

  setDaysBefore(days: number | null): void {
    this.update('day', days === null ? null : dayAt(this.editionDate(), days));
  }

  /** A time needs a day: that of the edition, unless another was chosen. */
  setStart(start: string): void {
    this.form.update((form) => ({
      ...form,
      start,
      day: parseTime(start) && !form.day ? this.editionDate() : form.day,
    }));
  }

  /** Shows the time as it was understood: « 9 » becomes « 09:00 ». */
  leaveTime(field: 'start' | 'end'): void {
    this.typing.set(null);
    const time = parseTime(this.form()[field]);
    if (time !== null && time !== this.form()[field]) this.update(field, time);
  }

  save(): void {
    if (!this.valid() || this.saving()) return;
    const form = this.form();
    const mission = this.mission();
    const fields = {
      title: form.title,
      department_id: form.departmentId ?? undefined,
      day: form.day ? toApiDate(form.day) : undefined,
      start: this.start() || undefined,
      end: (this.start() && this.end()) || undefined,
      place: form.place,
      people_needed: form.peopleNeeded ?? undefined,
      note: form.note,
    };
    this.saving.set(true);
    this.request(mission, fields).subscribe({
      next: () => this.done(),
      error: (error) => this.failed(error),
    });
  }

  private request(mission: MissionResponse | null, fields: IMissionRequest): Observable<unknown> {
    if (mission) return this.client.update_mission(mission.id, new MissionRequest(fields));
    const editionId = this.edition().id;
    const { isSeries, everyMinutes } = this.form();
    if (!isSeries) return this.client.create_mission(editionId, new MissionRequest(fields));
    const series = new MissionSeriesRequest({ ...fields, every_minutes: everyMinutes! });
    return this.client.create_mission_series(editionId, series);
  }

  remove(): void {
    const mission = this.mission();
    if (!mission) return;
    const people = mission.assignments.length;
    confirmDelete(this.confirmationService, {
      header: 'Supprimer la mission',
      message:
        `Supprimer « ${mission.title} » ? ` +
        (people
          ? `${people} personne${people > 1 ? 's y sont affectées' : ' y est affectée'}.`
          : "Personne n'y est affecté."),
      accept: () => {
        this.saving.set(true);
        this.client
          .delete_mission(mission.id)
          .subscribe({ next: () => this.done(), error: (error) => this.failed(error) });
      },
    });
  }

  private done(): void {
    this.saving.set(false);
    this.visible.set(false);
    this.saved.emit();
  }

  private failed(error: unknown): void {
    this.saving.set(false);
    this.messages.error(error);
  }
}
