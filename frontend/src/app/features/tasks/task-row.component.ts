import { DatePipe } from '@angular/common';
import { Component, computed, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';

import {
  DepartmentResponse,
  PlanningMemberResponse,
  TaskResponse,
  VolunteerResponse,
} from '../../core/api/api-client';
import { AssignFieldComponent } from '../planning/assign-field.component';
import { PersonBadgeComponent } from '../planning/person-badge.component';
import { PersonOption } from '../planning/planning-model';
import { dueLabel, groupOf } from './task-model';

/** One task: tick it, see who is in charge, or put someone in charge. */
@Component({
  selector: 'app-task-row',
  imports: [
    DatePipe,
    FormsModule,
    ButtonModule,
    CheckboxModule,
    AssignFieldComponent,
    PersonBadgeComponent,
  ],
  templateUrl: './task-row.component.html',
  styleUrl: './task-row.component.scss',
})
export class TaskRowComponent {
  readonly task = input.required<TaskResponse>();
  readonly today = input.required<Date>();
  readonly department = input<DepartmentResponse>();
  /** Its search field is open. */
  readonly assigning = input(false);
  readonly volunteers = input<VolunteerResponse[]>([]);
  readonly members = input<PlanningMemberResponse[]>([]);

  readonly tick = output<boolean>();
  readonly edit = output<void>();
  readonly assigningChange = output<boolean>();
  readonly assign = output<PersonOption>();
  readonly personClick = output<Event>();

  readonly due = computed(() => {
    const due = this.task().due;
    return due ? dueLabel(due, this.today()) : '';
  });
  readonly isLate = computed(
    () => !this.task().done_at && groupOf(this.task(), this.today()) === 'late',
  );
  /** The one in charge is not offered again. */
  readonly assigned = computed(() => {
    const assignee = this.task().assignee;
    return assignee ? [assignee] : [];
  });
}
