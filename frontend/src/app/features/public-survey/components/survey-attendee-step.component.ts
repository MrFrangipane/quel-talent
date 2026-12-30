import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { RadioButtonModule } from 'primeng/radiobutton';

import { PublicSurveyStore } from '../public-survey.store';

/** Step 2: which attendee of the order is answering. */
@Component({
  selector: 'app-survey-attendee-step',
  imports: [FormsModule, ButtonModule, RadioButtonModule],
  host: { class: 'flex flex-column gap-4' },
  template: `
    <h2 class="m-0">Qui êtes-vous ?</h2>
    <p class="m-0 text-color-secondary">Sélectionnez votre nom</p>
    <div class="flex flex-column gap-2">
      @for (attendee of store.attendees(); track attendee.attendee_id) {
        <div class="flex align-items-center gap-2">
          <p-radiobutton
            name="attendee"
            [inputId]="'attendee-' + attendee.attendee_id"
            [value]="attendee.attendee_id"
            [(ngModel)]="store.attendeeId"
          />
          <label [for]="'attendee-' + attendee.attendee_id" class="cursor-pointer">{{
            attendee.display_name
          }}</label>
        </div>
      }
    </div>
    <div class="flex">
      <p-button
        label="Retour"
        severity="secondary"
        icon="pi pi-arrow-left"
        (onClick)="store.goTo('order')"
      />
      <span class="flex-grow-1"></span>
      <p-button
        label="Suivant"
        icon="pi pi-arrow-right"
        iconPos="right"
        [disabled]="!store.attendeeId()"
        [loading]="store.busy()"
        (onClick)="store.selectAttendee()"
      />
    </div>
  `,
})
export class SurveyAttendeeStepComponent {
  readonly store = inject(PublicSurveyStore);
}
