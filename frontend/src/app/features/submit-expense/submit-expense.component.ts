import { Component } from '@angular/core';

import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { ProofSubmitFormComponent } from '../../shared/components/proof-submit-form.component';

@Component({
  selector: 'app-submit-expense',
  imports: [PageFrameComponent, ProofSubmitFormComponent],
  template: `
    <app-page-frame title="Enregistrer une dépense">
      <app-proof-submit-form kind="expense" />
    </app-page-frame>
  `,
})
export class SubmitExpenseComponent {}
