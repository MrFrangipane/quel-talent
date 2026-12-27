import { Component, inject, OnInit, output, signal } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { TooltipModule } from 'primeng/tooltip';

import { MailTemplatesClient, MailVariableResponse } from '../../../core/api/api-client';

/** What a template may use. A click asks to insert it where the cursor is. */
@Component({
  selector: 'app-variable-chips',
  imports: [ButtonModule, TooltipModule],
  template: `
    <div class="flex flex-wrap gap-1">
      @for (variable of variables(); track variable.name) {
        <p-button
          [label]="variable.name"
          size="small"
          severity="secondary"
          [outlined]="true"
          styleClass="py-1 px-2 text-xs font-mono"
          [pTooltip]="variable.description + ' — ex. ' + variable.example"
          tooltipPosition="top"
          (onClick)="insert.emit(snippet(variable))"
        />
      }
    </div>
  `,
})
export class VariableChipsComponent implements OnInit {
  private readonly client = inject(MailTemplatesClient);

  readonly insert = output<string>();
  readonly variables = signal<MailVariableResponse[]>([]);

  ngOnInit(): void {
    this.client.get_mail_variables().subscribe((variables) => this.variables.set(variables));
  }

  /** A value is inserted as `{{ name }}`; a condition or a list as its example block. */
  snippet(variable: MailVariableResponse): string {
    return variable.example.startsWith('{%') ? variable.example : `{{ ${variable.name} }}`;
  }
}
