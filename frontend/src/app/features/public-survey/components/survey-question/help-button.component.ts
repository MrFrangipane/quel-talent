import { Component, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';

/** The « ? » beside a question or an option that has an explanation. */
@Component({
  selector: 'app-help-button',
  imports: [ButtonModule],
  template: `
    <p-button
      type="button"
      icon="pi pi-question"
      severity="info"
      size="small"
      [rounded]="true"
      [outlined]="true"
      [ariaLabel]="label()"
      (onClick)="help.emit()"
    />
  `,
})
export class HelpButtonComponent {
  readonly label = input<string>();
  readonly help = output<void>();
}
