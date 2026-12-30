import { Component, computed, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';

import { SecretState } from '../../../../core/api/api-client';

/**
 * A key that is never shown again once saved: it can only be replaced or removed.
 * `value`: null leaves it as it is, empty removes it.
 */
@Component({
  selector: 'app-secret-field',
  imports: [FormsModule, ButtonModule, InputTextModule],
  template: `
    <div class="flex flex-column gap-1">
      <label [for]="inputId()">{{ label() }}</label>
      @if (value() === null && saved()) {
        <div class="flex flex-wrap align-items-center gap-2">
          @if (state() === SecretState.Unreadable) {
            <span class="text-red-500">
              <i class="pi pi-exclamation-triangle mr-1"></i>Ne peut plus être lu : saisissez-le à
              nouveau
            </span>
          } @else {
            <span class="text-color-secondary"><i class="pi pi-lock mr-1"></i>Enregistré</span>
          }
          <p-button
            label="Remplacer"
            size="small"
            severity="secondary"
            [text]="true"
            [ariaLabel]="'Remplacer : ' + label()"
            (onClick)="value.set('')"
          />
        </div>
      } @else {
        <div class="flex align-items-center gap-2">
          <input
            pInputText
            type="password"
            autocomplete="new-password"
            class="flex-grow-1"
            [id]="inputId()"
            [placeholder]="saved() ? 'Laisser vide pour le retirer' : ''"
            [ngModel]="value() ?? ''"
            (ngModelChange)="value.set($event)"
          />
          @if (saved()) {
            <p-button
              label="Garder l'actuel"
              size="small"
              severity="secondary"
              [text]="true"
              (onClick)="value.set(null)"
            />
          }
        </div>
      }
    </div>
  `,
})
export class SecretFieldComponent {
  readonly SecretState = SecretState;

  readonly inputId = input.required<string>();
  readonly label = input.required<string>();
  readonly state = input.required<SecretState>();
  readonly value = model.required<string | null>();
  readonly saved = computed(() => this.state() !== SecretState.Missing);
}
