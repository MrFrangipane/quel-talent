import { Component, computed, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';

import {
  AssignmentResponse,
  DepartmentResponse,
  MissionResponse,
  PlanningMemberResponse,
} from '../../core/api/api-client';
import { AssignFieldComponent } from './assign-field.component';
import { PersonBadgeComponent } from './person-badge.component';
import { Conflict, isUnderstaffed, missionTime } from './planning-model';
import { YouTagComponent } from '../../shared/components/you-tag.component';

/** One mission and who is on it: a line on wide screens, a card on phones. */
@Component({
  selector: 'app-mission-row',
  imports: [
    YouTagComponent,
    TooltipModule,
    ButtonModule,
    TagModule,
    AssignFieldComponent,
    PersonBadgeComponent,
  ],
  templateUrl: './mission-row.component.html',
  styleUrl: './mission-row.component.scss',
})
export class MissionRowComponent {
  readonly mission = input.required<MissionResponse>();
  readonly department = input<DepartmentResponse>();
  /** Its people who are on another mission at the same time. */
  readonly conflicts = input<Conflict[]>([]);
  readonly editable = input(false);
  /** Its search field is open. */
  readonly assigning = input(false);
  readonly members = input<PlanningMemberResponse[]>([]);

  readonly edit = output<void>();
  readonly assigningChange = output<boolean>();
  readonly assign = output<PlanningMemberResponse>();
  readonly personClick = output<{ event: Event; assignment: AssignmentResponse }>();

  readonly time = computed(() => missionTime(this.mission()));
  readonly understaffed = computed(() => isUnderstaffed(this.mission()));
  readonly count = computed(() => {
    const { people_needed: needed, assignments } = this.mission();
    return needed ? `${assignments.length}/${needed}` : '';
  });
}
