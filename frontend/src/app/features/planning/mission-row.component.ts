import { Component, computed, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';

import {
  AssignmentResponse,
  DepartmentResponse,
  MissionResponse,
  PlanningMemberResponse,
  VolunteerResponse,
} from '../../core/api/api-client';
import { AssignFieldComponent } from './assign-field.component';
import { PersonBadgeComponent } from './person-badge.component';
import { missionTime, PersonOption } from './planning-model';

/** One mission and who is on it: a line on wide screens, a card on phones. */
@Component({
  selector: 'app-mission-row',
  imports: [ButtonModule, AssignFieldComponent, PersonBadgeComponent],
  templateUrl: './mission-row.component.html',
  styleUrl: './mission-row.component.scss',
})
export class MissionRowComponent {
  readonly mission = input.required<MissionResponse>();
  readonly department = input<DepartmentResponse>();
  readonly editable = input(false);
  /** Its search field is open. */
  readonly assigning = input(false);
  readonly volunteers = input<VolunteerResponse[]>([]);
  readonly members = input<PlanningMemberResponse[]>([]);

  readonly edit = output<void>();
  readonly assigningChange = output<boolean>();
  readonly assign = output<PersonOption>();
  readonly personClick = output<{ event: Event; assignment: AssignmentResponse }>();

  readonly time = computed(() => missionTime(this.mission()));
  readonly count = computed(() => {
    const { people_needed: needed, assignments } = this.mission();
    return needed ? `${assignments.length}/${needed}` : '';
  });
}
