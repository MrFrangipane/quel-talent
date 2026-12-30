import { CurrencyPipe } from '@angular/common';
import { Component, computed, inject, input, model, output, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { SelectButtonModule } from 'primeng/selectbutton';

import { ExpenseProofResponse } from '../../core/api/api-client';
import { LayoutService } from '../../core/layout.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { ProofEditorComponent } from '../../shared/components/proof-editor.component';
import { ProofOriginalButtonComponent } from '../../shared/components/proof-original-button.component';
import { ProofViewerComponent } from '../../shared/components/proof-viewer.component';
import { ZoomHintComponent } from '../../shared/components/zoom-hint.component';
import { Decision, ReviewDecisionComponent } from './review-decision.component';
import { ReviewQueue } from './review-queue';

/** One expense under review: its proof, its details (always editable) and the decision. */
@Component({
  selector: 'app-review-panel',
  imports: [
    CurrencyPipe,
    FormsModule,
    SelectButtonModule,
    ProofEditorComponent,
    ProofOriginalButtonComponent,
    ProofViewerComponent,
    ReviewDecisionComponent,
    ZoomHintComponent,
  ],
  templateUrl: './review-panel.component.html',
  styleUrl: './review-panel.component.scss',
})
export class ReviewPanelComponent {
  readonly store = inject(ReferenceDataStore);
  readonly layout = inject(LayoutService);
  readonly queue = inject(ReviewQueue);

  readonly proof = input.required<ExpenseProofResponse>();
  readonly reviewing = input(false);
  readonly move = output<number>();
  readonly decide = output<Decision>();

  /** The details form: its unsaved changes guard navigation. */
  readonly editor = viewChild(ProofEditorComponent);
  readonly dirty = computed(() => this.editor()?.dirty() ?? false);
  /** Narrow screens show the proof and the details as tabs. */
  readonly tab = model<'proof' | 'details'>('proof');
  readonly tabs = computed(() => [
    { label: 'Justificatif', value: 'proof' },
    { label: this.dirty() ? 'Détails •' : 'Détails', value: 'details' },
  ]);
}
