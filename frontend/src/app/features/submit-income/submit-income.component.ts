import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MessageModule } from 'primeng/message';

import { Permission } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { ProofSubmitFormComponent } from '../../shared/components/proof-submit-form.component';

/** Members regularly took this form for the expense one: a banner says which it is, and links to it. */
@Component({
  selector: 'app-submit-income',
  imports: [RouterLink, MessageModule, PageFrameComponent, ProofSubmitFormComponent],
  template: `
    <app-page-frame title="Enregistrer une recette">
      <p-message severity="success" icon="pi pi-arrow-down-left" styleClass="w-full mb-3">
        <div class="line-height-3">
          <strong>Vous enregistrez une recette</strong> : de l'argent reçu par l'organisation.
          @if (canSubmitExpenses) {
            <div>
              Vous avez payé quelque chose ?
              <a routerLink="/submit-expense" class="font-semibold underline">
                Enregistrer une dépense
              </a>
            </div>
          }
        </div>
      </p-message>
      <app-proof-submit-form kind="income" />
    </app-page-frame>
  `,
})
export class SubmitIncomeComponent {
  readonly canSubmitExpenses = inject(AuthService).can(Permission.Submit_expenses);
}
