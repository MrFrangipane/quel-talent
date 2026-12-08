import { Component, inject, OnInit } from '@angular/core';
import { ConfirmationService } from 'primeng/api';

import { showAlert } from '../../core/utils/alert';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { ProofSubmitFormComponent } from '../../shared/components/proof-submit-form.component';

@Component({
  selector: 'app-submit-income',
  imports: [PageFrameComponent, ProofSubmitFormComponent],
  template: `
    <app-page-frame title="Enregistrer une recette">
      <app-proof-submit-form kind="income" />
    </app-page-frame>
  `,
})
export class SubmitIncomeComponent implements OnInit {
  private readonly confirmationService = inject(ConfirmationService);

  ngOnInit(): void {
    // Same warning as the legacy page: members regularly confused income and expense forms.
    setTimeout(() =>
      showAlert(
        this.confirmationService,
        '!! Attention !!',
        "Cette page permet d'enregistrer une <b>recette</b><br/>Pour enregistrer une dépense, utilisez 'Enregistrer une dépense' dans le menu",
        { acceptLabel: 'Je dépose une recette' },
      ),
    );
  }
}
