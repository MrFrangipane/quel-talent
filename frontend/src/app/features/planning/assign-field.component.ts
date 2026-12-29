import {
  afterNextRender,
  Component,
  computed,
  ElementRef,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AutoCompleteModule } from 'primeng/autocomplete';

import {
  AssignmentResponse,
  PlanningMemberResponse,
  VolunteerResponse,
} from '../../core/api/api-client';
import { PersonBadgeComponent } from './person-badge.component';
import { PersonOption, personOptions } from './planning-model';

/** Search field that puts people on a mission. Stays open after each one, for the next. */
@Component({
  selector: 'app-assign-field',
  imports: [FormsModule, AutoCompleteModule, PersonBadgeComponent],
  template: `
    <p-autocomplete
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
      emptyMessage="Déjà sur la mission, ou personne à proposer"
      placeholder="Ajouter quelqu'un…"
      ariaLabel="Ajouter quelqu'un à la mission"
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
  readonly assignments = input.required<AssignmentResponse[]>();
  readonly chosen = output<PersonOption>();
  readonly closed = output<void>();

  readonly text = signal<string | PersonOption>('');
  readonly suggestions = signal<PersonOption[]>([]);
  listOpen = false;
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

  choose(option: PersonOption): void {
    this.chosen.emit(option);
    // After PrimeNG has written the name of the person in the field.
    setTimeout(() => this.text.set(''));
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
