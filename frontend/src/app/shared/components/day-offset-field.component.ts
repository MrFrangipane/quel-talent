import { Component, computed, ElementRef, input, model, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { DatePickerModule } from 'primeng/datepicker';
import { InputTextModule } from 'primeng/inputtext';
import { Popover, PopoverModule } from 'primeng/popover';
import { SelectButtonModule } from 'primeng/selectbutton';

import {
  dayAt,
  DayDirection,
  daysBeforeLabel,
  daysBeforeOf,
  MAX_DAY_OFFSET,
  parseDayOffset,
  shortcutRows,
} from '../../core/utils/day-offset';
import { LOCALE } from '../../core/utils/locale';

/** Dates have no such limit: only what can be typed. */
const MAX_TYPED = 9999;

const shortDate = new Intl.DateTimeFormat(LOCALE, {
  weekday: 'short',
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
});

/**
 * Picks a day counted from that of the event: the usual ones in one click, any other by its number. When the
 * date of the event is known, also from a calendar.
 */
@Component({
  selector: 'app-day-offset-field',
  imports: [
    FormsModule,
    ButtonModule,
    DatePickerModule,
    InputTextModule,
    PopoverModule,
    SelectButtonModule,
  ],
  host: { class: 'block' },
  template: `
    <button
      #trigger
      type="button"
      class="trigger"
      [id]="inputId()"
      aria-haspopup="dialog"
      [attr.aria-expanded]="opened()"
      [attr.aria-label]="ariaLabel() + ' : ' + label()"
      (click)="popover.toggle($event)"
    >
      <span class="trigger__label" [class.trigger__label--none]="value() === null">{{
        label()
      }}</span>
      <i class="pi pi-chevron-down" aria-hidden="true"></i>
    </button>
    <p-popover
      #popover
      appendTo="body"
      [styleClass]="eventDate() ? 'day-popover' : ''"
      [ariaLabel]="ariaLabel()"
      [focusOnShow]="false"
      (onShow)="open()"
      (onHide)="opened.set(false)"
    >
      <div #panel class="panel" tabindex="-1" (keydown.escape)="trigger.focus()">
        <div class="choices">
          @for (row of rows(); track row.name) {
            <div class="row" role="group" [attr.aria-label]="row.name">
              @for (days of row.days; track days) {
                <button
                  pButton
                  type="button"
                  size="small"
                  [severity]="days === value() ? 'primary' : 'secondary'"
                  [outlined]="days !== value()"
                  [attr.aria-pressed]="days === value()"
                  [label]="dayLabel(days)"
                  (click)="pick(days)"
                ></button>
              }
            </div>
          }
          <div class="other" role="group" aria-label="Autre jour">
            <input
              pInputText
              class="other__days"
              inputmode="numeric"
              autocomplete="off"
              enterkeyhint="done"
              maxlength="4"
              aria-label="Nombre de jours"
              [ngModel]="typed()"
              (ngModelChange)="setTyped($event)"
              (keydown.enter)="$event.preventDefault(); close()"
            />
            <span>jours</span>
            <p-selectbutton
              [options]="directions"
              optionLabel="label"
              optionValue="value"
              [ngModel]="direction()"
              (ngModelChange)="setDirection($event)"
              [allowEmpty]="false"
              size="small"
              ariaLabel="Avant ou après l'évènement"
            />
          </div>
          @if (error()) {
            <small class="text-red-600" role="alert">{{ error() }}</small>
          }
          <button
            pButton
            type="button"
            size="small"
            severity="secondary"
            [text]="true"
            [attr.aria-pressed]="value() === null"
            [label]="none()"
            (click)="pick(null)"
          ></button>
        </div>
        @if (eventDate(); as eventDate) {
          @for (opening of [openings()]; track opening) {
            <p-date-picker
              [inline]="true"
              [ngModel]="chosenDate()"
              (ngModelChange)="pick(daysBeforeOf(eventDate, $event))"
              [defaultDate]="eventDate"
            >
              <ng-template #date let-day>
                <span class="day" [class.day--event]="isEventDay(day)">{{ day.day }}</span>
              </ng-template>
            </p-date-picker>
          }
        }
      </div>
    </p-popover>
  `,
  styleUrl: './day-offset-field.component.scss',
})
export class DayOffsetFieldComponent {
  /** Days before the event, negative after it; null without a day. */
  readonly value = model.required<number | null>();
  readonly shortcuts = input.required<number[]>();
  /** What the field shows without a day, and the choice that takes it off. */
  readonly none = input.required<string>();
  readonly ariaLabel = input.required<string>();
  /** For the `<label>` of the field. */
  readonly inputId = input<string>();
  /** Shows the dates, and the calendar. */
  readonly eventDate = input<Date | null>(null);

  readonly directions: { value: DayDirection; label: string }[] = [
    { value: 'before', label: 'avant' },
    { value: 'after', label: 'après' },
  ];
  readonly dayLabel = daysBeforeLabel;
  readonly daysBeforeOf = daysBeforeOf;
  readonly chosenDate = computed(() => {
    const [eventDate, value] = [this.eventDate(), this.value()];
    return eventDate && value !== null ? dayAt(eventDate, value) : null;
  });
  readonly rows = computed(() => shortcutRows(this.shortcuts()));
  readonly label = computed(() => {
    const [value, date] = [this.value(), this.chosenDate()];
    if (value === null) return this.none();
    return date ? `${shortDate.format(date)} · ${daysBeforeLabel(value)}` : daysBeforeLabel(value);
  });

  readonly opened = signal(false);
  /** A new calendar each time: it starts at the month of the day, whichever was last looked at. */
  readonly openings = signal(0);
  readonly typed = signal('');
  readonly direction = signal<DayDirection>('before');
  /** The day when the panel opened. */
  private initial: number | null = null;
  private readonly max = computed(() => (this.eventDate() ? MAX_TYPED : MAX_DAY_OFFSET));
  private readonly typedDays = computed(() =>
    parseDayOffset(this.typed(), this.direction(), this.max()),
  );
  readonly error = computed(() =>
    this.typed().trim() && this.typedDays() === null
      ? `Indiquez un nombre de 0 à ${this.max()}.`
      : '',
  );

  private readonly popover = viewChild.required(Popover);
  private readonly trigger = viewChild.required<ElementRef<HTMLElement>>('trigger');
  private readonly panel = viewChild<ElementRef<HTMLElement>>('panel');

  /** The number starts from the current day. The focus goes to a button: no keyboard pops up on phones. */
  open(): void {
    const value = this.value();
    this.initial = value;
    this.opened.set(true);
    this.openings.update((count) => count + 1);
    this.typed.set(value === null ? '' : `${Math.abs(value)}`);
    this.direction.set(value !== null && value < 0 ? 'after' : 'before');
    const panel = this.panel()?.nativeElement;
    const button =
      panel?.querySelector<HTMLElement>('button[aria-pressed="true"]') ??
      panel?.querySelector<HTMLElement>('button');
    button?.focus({ preventScroll: true });
  }

  pick(days: number | null): void {
    this.value.set(days);
    this.close();
  }

  isEventDay({ day, month, year }: { day: number; month: number; year: number }): boolean {
    return this.eventDate()?.getTime() === new Date(year, month, day).getTime();
  }

  setTyped(typed: string): void {
    this.typed.set(typed);
    this.applyTyped();
  }

  setDirection(direction: DayDirection): void {
    this.direction.set(direction);
    this.applyTyped();
  }

  close(): void {
    this.trigger().nativeElement.focus();
    this.popover().hide();
  }

  /** At once, as there is nothing to confirm. What is not a number of days puts back the day there was. */
  private applyTyped(): void {
    this.value.set(this.typedDays() ?? this.initial);
  }
}
