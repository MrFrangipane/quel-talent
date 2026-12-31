import {
  CdkDrag,
  CdkDragDrop,
  CdkDragHandle,
  CdkDropList,
  moveItemInArray,
} from '@angular/cdk/drag-drop';
import {
  afterNextRender,
  Component,
  ElementRef,
  inject,
  Injector,
  signal,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TooltipModule } from 'primeng/tooltip';

import { ReferenceDataStore } from '../../core/reference-data.store';
import { MISSION_DAY_SHORTCUTS } from '../../core/utils/day-offset';
import { DayOffsetFieldComponent } from '../../shared/components/day-offset-field.component';
import { EmojiSelectComponent } from '../../shared/components/emoji-select.component';
import {
  IS_TOUCH_DEVICE,
  NoTouchAutofocusDirective,
} from '../../shared/directives/no-touch-autofocus.directive';
import { EditableLines } from './editable-lines';
import { parseTime } from '../planning/planning-model';
import {
  isBlankLine,
  lineSummary,
  missionLineError,
  MissionLineForm,
  newMissionLine,
  SHIFT_OPTIONS,
  shiftsLabel,
  TimeField,
  timesOf,
} from './mission-template-model';

/** The missions of a list being prepared, each in words. The one that is open shows its fields. */
@Component({
  selector: 'app-mission-template-lines',
  imports: [
    TooltipModule,
    CdkDrag,
    CdkDragHandle,
    CdkDropList,
    FormsModule,
    ButtonModule,
    InputNumberModule,
    InputTextModule,
    NoTouchAutofocusDirective,
    SelectModule,
    EmojiSelectComponent,
    DayOffsetFieldComponent,
  ],
  host: { class: 'flex flex-column gap-2' },
  templateUrl: './mission-template-lines.component.html',
  styleUrl: './mission-template-lines.component.scss',
})
export class MissionTemplateLinesComponent extends EditableLines<MissionLineForm> {
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly viewInjector = inject(Injector);
  private readonly dropList = viewChild.required(CdkDropList);
  readonly store = inject(ReferenceDataStore);
  readonly dayShortcuts = MISSION_DAY_SHORTCUTS;
  readonly shiftOptions = SHIFT_OPTIONS;
  readonly summary = lineSummary;
  /** The key of the open line. */
  readonly openKey = signal<number | null>(null);
  /** The time being typed: what is wrong with it is said once it is left. */
  readonly typing = signal<{ key: number; field: TimeField } | null>(null);

  constructor() {
    super();
    afterNextRender(() => {
      const scrolling = this.host.nativeElement.closest<HTMLElement>('.p-dialog-content');
      const list = this.dropList()._dropListRef;
      // Dragging to the edge scrolls the dialog, which the list does not find by itself.
      if (scrolling) {
        list.beforeStarted.subscribe(() => list.withScrollableParents([scrolling]));
      }
    });
  }

  open(line: MissionLineForm): void {
    this.show(line.key);
    if (!IS_TOUCH_DEVICE) this.focusIn(line.key, '.line__title');
  }

  close(line: MissionLineForm): void {
    this.show(null);
    this.focusIn(line.key, '.summary__open');
  }

  /** A new line is always typed in at once. */
  protected override focus(index: number): void {
    const { key } = this.lines()[index];
    this.show(key);
    this.focusIn(key, '.line__title');
  }

  /** One at a time. A line that was left empty goes away. */
  private show(key: number | null): void {
    this.openKey.set(key);
    const kept = this.lines().filter((line) => line.key === key || !isBlankLine(line));
    if (kept.length < this.lines().length) this.lines.set(kept);
  }

  drop({ previousIndex, currentIndex }: CdkDragDrop<unknown>): void {
    this.move(previousIndex, currentIndex);
  }

  /** The same as dragging, with the arrow keys. */
  moveByKey(event: Event, line: MissionLineForm, from: number, by: number): void {
    event.preventDefault(); // the dialog would scroll
    const to = from + by;
    if (to < 0 || to >= this.lines().length) return;
    this.move(from, to);
    this.focusIn(line.key, '.summary__handle');
  }

  private move(from: number, to: number): void {
    if (from === to) return;
    const lines = [...this.lines()];
    moveItemInArray(lines, from, to);
    this.lines.set(lines);
  }

  private focusIn(key: number, selector: string): void {
    const find = () =>
      this.host.nativeElement.querySelector<HTMLElement>(`[data-key="${key}"] ${selector}`);
    afterNextRender(() => find()?.focus(), { injector: this.viewInjector });
  }

  protected lineAfter(line: MissionLineForm | undefined, title: string): MissionLineForm {
    return newMissionLine({
      title,
      departmentId: line?.departmentId ?? null,
      daysBefore: line?.daysBefore ?? null,
    });
  }

  /** A time needs a day: that of the event, unless another was chosen. */
  setStart(line: MissionLineForm, start: string): void {
    this.update(line, { start, daysBefore: line.daysBefore ?? (parseTime(start) ? 0 : null) });
  }

  /** Shows the time as it was understood: « 9 » becomes « 09:00 ». */
  leaveTime(line: MissionLineForm, field: TimeField): void {
    this.typing.set(null);
    // Left right after the last key, the view still has the line without it.
    const typed = this.lines().find((item) => item.key === line.key)?.[field] ?? '';
    const time = parseTime(typed);
    if (time !== null && time !== typed) this.update(line, { [field]: time });
  }

  hasPeriod(line: MissionLineForm): boolean {
    const { start, end } = timesOf(line);
    return !!start && !!end;
  }

  error(line: MissionLineForm): string {
    const typing = this.typing();
    return missionLineError(line, typing?.key === line.key ? typing.field : undefined);
  }

  shifts(line: MissionLineForm): string {
    const { shifts } = timesOf(line);
    return shifts ? shiftsLabel(shifts, line.everyMinutes!) : '';
  }
}
