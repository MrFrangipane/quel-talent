import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { TooltipModule } from 'primeng/tooltip';

import { PlanningMemberResponse, TaskResponse, VolunteerResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { fromApiDateTime } from '../../core/utils/dates';
import { AssignFieldComponent } from '../planning/assign-field.component';
import { PersonBadgeComponent } from '../planning/person-badge.component';
import { PersonOption } from '../planning/planning-model';
import { dueLabel, groupOf } from './task-model';

/** One task: tick it, see who is in charge, or put someone in charge. */
@Component({
  selector: 'app-task-row',
  imports: [
    TooltipModule,
    DatePipe,
    FormsModule,
    RouterLink,
    ButtonModule,
    CheckboxModule,
    AssignFieldComponent,
    PersonBadgeComponent,
  ],
  templateUrl: './task-row.component.html',
  styleUrl: './task-row.component.scss',
})
export class TaskRowComponent {
  readonly store = inject(ReferenceDataStore);

  readonly task = input.required<TaskResponse>();
  readonly today = input.required<Date>();
  /** In the lists of one's own tasks: says which edition it is for, and leaves out the person. */
  readonly editionId = input<number>();
  /** Its search field is open. */
  readonly assigning = input(false);
  readonly volunteers = input<VolunteerResponse[]>([]);
  readonly members = input<PlanningMemberResponse[]>([]);

  readonly tick = output<boolean>();
  readonly edit = output<void>();
  readonly assigningChange = output<boolean>();
  readonly assign = output<PersonOption>();
  readonly personClick = output<Event>();

  readonly department = computed(() =>
    this.store.departmentsById().get(this.task().department_id ?? 0),
  );
  readonly due = computed(() => {
    const due = this.task().due;
    return due ? dueLabel(due, this.today()) : '';
  });
  readonly doneAt = computed(() => fromApiDateTime(this.task().done_at));
  readonly isLate = computed(
    () => !this.task().done_at && groupOf(this.task(), this.today()) === 'late',
  );
  /** The one in charge is not offered again. */
  readonly assigned = computed(() => {
    const assignee = this.task().assignee;
    return assignee ? [assignee] : [];
  });
}
