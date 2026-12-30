import { Component, computed, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { ColorPickerModule } from 'primeng/colorpicker';
import { InputTextModule } from 'primeng/inputtext';
import { TooltipModule } from 'primeng/tooltip';

import { isHexColor, withHash } from '../../core/utils/colors';

/** A color, picked or typed (#rrggbb), or none. */
@Component({
  selector: 'app-color-field',
  imports: [TooltipModule, FormsModule, ButtonModule, ColorPickerModule, InputTextModule],
  template: `
    <div class="flex align-items-center gap-1">
      <p-colorpicker
        [ngModel]="valid() ? value() : '#ffffff'"
        (ngModelChange)="value.set(withHash($event))"
        class="swatch"
        appendTo="body"
      />
      <input
        pInputText
        class="p-inputtext-sm font-mono"
        style="width: 6.5rem"
        maxlength="7"
        [placeholder]="placeholder()"
        [attr.aria-label]="label()"
        [invalid]="!!value() && !valid()"
        [ngModel]="value()"
        (ngModelChange)="value.set($event.trim())"
      />
      @if (value() && !required()) {
        <p-button
          icon="pi pi-times"
          size="small"
          severity="secondary"
          [text]="true"
          pTooltip="Retirer"
          tooltipPosition="top"
          [ariaLabel]="'Retirer : ' + label()"
          (onClick)="value.set('')"
        />
      }
    </div>
  `,
  styles: `
    /* White, or no color, would be invisible on the page. */
    .swatch {
      line-height: 0;
      border: 1px solid var(--p-inputtext-border-color);
      border-radius: var(--p-border-radius-md);
    }
  `,
})
export class ColorFieldComponent {
  readonly label = input.required<string>();
  readonly required = input(false);
  readonly placeholder = input('Aucune');
  readonly value = model.required<string>();
  readonly valid = computed(() => isHexColor(this.value()));
  readonly withHash = withHash;
}
