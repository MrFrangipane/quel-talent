import { Component, input } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { PopoverModule } from 'primeng/popover';
import { TooltipModule } from 'primeng/tooltip';

import { ProofStateResponse } from '../../core/api/api-client';

type Severity =
  'success' | 'info' | 'warn' | 'danger' | 'help' | 'primary' | 'secondary' | 'contrast';

/** Round state icon with a popover (state description + accountant comment). */
@Component({
  selector: 'app-state-badge',
  imports: [TooltipModule, ButtonModule, PopoverModule],
  template: `
    @if (internal()) {
      <p-button
        icon="pi pi-receipt"
        pTooltip="Dépense interne"
        tooltipPosition="top"
        ariaLabel="Dépense interne"
        size="small"
        [rounded]="true"
        severity="warn"
        (onClick)="popover.toggle($event)"
      />
      <p-popover #popover appendTo="body">
        <div class="text-xs">
          <p class="font-bold m-0">Dépense interne</p>
          <p class="font-italic m-0">Effectuée avec le compte de l'organisation</p>
        </div>
      </p-popover>
    } @else {
      <p-button
        [icon]="state().icon"
        [pTooltip]="state().name"
        tooltipPosition="top"
        [ariaLabel]="state().name"
        size="small"
        [rounded]="true"
        [severity]="severity(state().color)"
        (onClick)="popover.toggle($event)"
      />
      <p-popover #popover appendTo="body">
        <div class="text-xs">
          <p class="font-bold m-0">{{ state().name }}</p>
          <p class="m-0">{{ state().description }}</p>
          @if (comment()) {
            <p class="font-italic m-0 mt-1">{{ comment() }}</p>
          }
        </div>
      </p-popover>
    }
  `,
})
export class StateBadgeComponent {
  readonly state = input.required<ProofStateResponse>();
  readonly comment = input('');
  readonly internal = input(false);

  severity(color: string): Severity {
    return (color || 'secondary') as Severity;
  }
}
