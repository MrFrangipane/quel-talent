import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { ImageModule } from 'primeng/image';
import { InputTextModule } from 'primeng/inputtext';

import { PublicSurveyStore } from '../public-survey.store';

/** Step 1: the HelloAsso order number, checked by the server. */
@Component({
  selector: 'app-survey-order-step',
  imports: [FormsModule, ButtonModule, ImageModule, InputTextModule],
  host: { class: 'flex flex-column gap-4' },
  template: `
    <p-image
      src="media/numero-commande-hello-asso.png"
      alt="Où trouver votre numéro de commande"
      [preview]="true"
      imageClass="w-full"
    />
    <p class="m-0">
      Entrez votre <b>numéro de commande HelloAsso</b> pour accéder au questionnaire.
    </p>
    <p class="m-0">Il se trouve dans le <b>email envoyé par HelloAsso</b>.</p>
    <input
      pInputText
      inputmode="numeric"
      placeholder="Exemple : 123456789"
      autocomplete="on"
      [(ngModel)]="store.orderId"
      (keyup.enter)="store.lookupOrder()"
    />
    <div class="flex justify-content-end">
      <p-button
        label="Continuer"
        icon="pi pi-arrow-right"
        iconPos="right"
        [disabled]="!store.orderId().trim()"
        [loading]="store.busy()"
        (onClick)="store.lookupOrder()"
      />
    </div>
  `,
})
export class SurveyOrderStepComponent {
  readonly store = inject(PublicSurveyStore);
}
