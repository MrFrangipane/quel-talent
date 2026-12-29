import { NgTemplateOutlet } from '@angular/common';
import { Component, contentChild, input, TemplateRef } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';

import { BackClosesDialogDirective } from '../../shared/directives/back-closes-dialog.directive';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import { Template, TemplatesCard } from './templates-card';

/** The table and the dialog of a `TemplatesCard`. The content is an `ng-template`: the editor of the lines. */
@Component({
  selector: 'app-templates-card-view',
  imports: [
    FormsModule,
    NgTemplateOutlet,
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    ButtonModule,
    CardModule,
    DialogModule,
    InputTextModule,
    TableModule,
  ],
  templateUrl: './templates-card-view.component.html',
})
export class TemplatesCardViewComponent<TItem extends Template, TLine> {
  readonly card = input.required<TemplatesCard<TItem, TLine>>();
  readonly title = input.required<string>();
  readonly intro = input.required<string>();
  /** « Tâches » */
  readonly linesLabel = input.required<string>();
  readonly namePlaceholder = input('');
  readonly editor = contentChild.required(TemplateRef);
}
