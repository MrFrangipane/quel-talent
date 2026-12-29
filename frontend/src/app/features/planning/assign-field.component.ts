import {
  afterNextRender,
  Component,
  computed,
  ElementRef,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { FormsModule, NgModel } from '@angular/forms';
import { AutoComplete, AutoCompleteModule } from 'primeng/autocomplete';

import { PlanningMemberResponse, VolunteerResponse } from '../../core/api/api-client';
import { PersonBadgeComponent } from './person-badge.component';
import { PersonOption, personOptions } from './planning-model';

/** Search field that puts people on a mission or a task. Stays open after each one, for the next. */
@Component({
  selector: 'app-assign-field',
  imports: [FormsModule, AutoCompleteModule, PersonBadgeComponent],
  template: `
    <p-autocomplete
      #field
      (click)="reopen(field, $event)"
      [ngModel]="text()"
      (ngModelChange)="text.set($event ?? '')"
      [suggestions]="suggestions()"
      (completeMethod)="suggest($event.query)"
      (onSelect)="choose($event.value)"
      optionLabel="name"
      dataKey="key"
      [autoOptionFocus]="!!text()"
      [completeOnFocus]="true"
      [minQueryLength]="0"
      [delay]="100"
      [maxlength]="255"
      emptyMessage="Personne d'autre à proposer"
      placeholder="Ajouter quelqu'un…"
      [ariaLabel]="label()"
      size="small"
      appendTo="body"
      (keydown.escape)="closed.emit()"
      (onShow)="listOpen = true"
      (onHide)="listOpen = false; closeIfLeft()"
      (onBlur)="closeIfLeft()"
    >
      <ng-template #item let-option>
        <div class="flex align-items-center gap-2">
          @if (option.kind === 'new') {
            <i class="pi pi-plus text-primary"></i>
            <span>Ajouter « {{ option.name }} »</span>
          } @else {
            <app-person-badge [name]="option.name" [emoji]="option.emoji" />
            <span>{{ option.name }}</span>
            @if (option.kind === 'member') {
              <span class="text-sm text-color-secondary">membre</span>
            }
          }
        </div>
      </ng-template>
    </p-autocomplete>
  `,
})
export class AssignFieldComponent {
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  readonly volunteers = input.required<VolunteerResponse[]>();
  readonly members = input.required<PlanningMemberResponse[]>();
  /** Those who are not offered again. */
  readonly assignments = input.required<{ volunteer_id: number }[]>();
  readonly label = input("Ajouter quelqu'un à la mission");
  readonly chosen = output<PersonOption>();
  readonly closed = output<void>();

  readonly text = signal<string | PersonOption>('');
  readonly suggestions = signal<PersonOption[]>([]);
  listOpen = false;
  private readonly model = viewChild.required(NgModel);
  /** Just chosen: the list takes a moment to close, and a double click would add them twice. */
  private justChosen = '';
  private readonly assignedIds = computed(
    () => new Set(this.assignments().map((item) => item.volunteer_id)),
  );

  constructor() {
    afterNextRender(() => this.host.nativeElement.querySelector('input')?.focus());
  }

  suggest(query: string): void {
    this.suggestions.set(
      personOptions(query, this.volunteers(), this.members(), this.assignedIds()),
    );
  }

  /** PrimeNG opens the list when the field gets the focus, but it keeps it after each person. */
  reopen(field: AutoComplete, event: Event): void {
    const input = event.target;
    if (!this.listOpen && input instanceof HTMLInputElement) {
      field.search(event, input.value, 'focus');
    }
  }

  choose(option: PersonOption): void {
    if (this.justChosen !== option.name) this.chosen.emit(option);
    this.justChosen = option.name;
    setTimeout(() => (this.justChosen = ''), 500);
    // After PrimeNG has written the name in the field. Emptying `text` is not enough: when Angular has not
    // seen the name in it yet, it sees no change and the name stays.
    setTimeout(() => {
      this.model().control.setValue('', { emitViewToModelChange: false });
      this.text.set('');
    });
  }

  /**
   * Leaving the field empty closes it; a half-typed name stays. Not while the list is open:
   * pressing the mouse on a name takes the focus away before the click chooses it.
   */
  closeIfLeft(): void {
    const focused = this.host.nativeElement.contains(document.activeElement);
    if (!this.listOpen && !focused && !this.text()) this.closed.emit();
  }
}
