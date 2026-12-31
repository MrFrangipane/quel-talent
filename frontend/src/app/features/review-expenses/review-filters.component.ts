import { Component, computed, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { CheckboxModule } from 'primeng/checkbox';
import { SelectModule } from 'primeng/select';
import { ToolbarModule } from 'primeng/toolbar';

import { ReferenceDataStore } from '../../core/reference-data.store';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import { ReviewQueue } from './review-queue';
import { LOCALE } from '../../core/utils/locale';
import { YouTagComponent } from '../../shared/components/you-tag.component';

/** Which expenses the review lists: event, member, already paid or rejected, internal. */
@Component({
  selector: 'app-review-filters',
  imports: [
    YouTagComponent,
    NoTouchAutofocusDirective,
    FormsModule,
    CheckboxModule,
    SelectModule,
    ToolbarModule,
  ],
  template: `
    <p-toolbar styleClass="mb-3">
      <ng-template #start>
        <!-- The event filter is the shell's current event; "Tous" lifts it for this page only. -->
        <div class="flex flex-wrap gap-3 align-items-center">
          <div class="flex align-items-center">
            <p-checkbox
              inputId="all-events"
              [binary]="true"
              [ngModel]="queue.allEvents()"
              (ngModelChange)="queue.allEvents.set($event)"
            />
            <label for="all-events" class="ml-2 cursor-pointer">Tous les évènements</label>
          </div>
          <p-select
            [options]="members()"
            [ngModel]="queue.member()"
            (ngModelChange)="queue.member.set($event)"
            optionLabel="display_name"
            placeholder="Membre"
            [showClear]="true"
            [filter]="true"
            filterBy="display_name,email"
            appendTo="body"
            size="small"
            styleClass="w-full md:w-15rem"
          >
            <ng-template #item let-user>
              <span class="mr-2">{{ user.display_name }}</span>
              <app-you-tag [userId]="user.id" />
            </ng-template>
          </p-select>
          <div class="flex align-items-center">
            <p-checkbox
              inputId="paid-rejected"
              [binary]="true"
              [ngModel]="queue.showPaidRejected()"
              (ngModelChange)="queue.showPaidRejected.set($event)"
            />
            <label for="paid-rejected" class="ml-2 cursor-pointer">Payées / Rejetées</label>
          </div>
          <div class="flex align-items-center">
            <p-checkbox
              inputId="internal"
              [binary]="true"
              [ngModel]="queue.showInternal()"
              (ngModelChange)="queue.showInternal.set($event)"
            />
            <label for="internal" class="ml-2 cursor-pointer">Internes</label>
          </div>
        </div>
      </ng-template>
    </p-toolbar>
  `,
})
export class ReviewFiltersComponent {
  readonly queue = inject(ReviewQueue);
  private readonly store = inject(ReferenceDataStore);

  readonly members = computed(() =>
    [...this.store.users()].sort((a, b) => a.display_name.localeCompare(b.display_name, LOCALE)),
  );
}
