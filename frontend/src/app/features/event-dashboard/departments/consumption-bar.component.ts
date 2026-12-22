import { PercentPipe } from '@angular/common';
import { Component, computed, input } from '@angular/core';

/** Share of a budget already spent: a bar that turns amber, then red over 100 %. */
@Component({
  selector: 'app-consumption-bar',
  imports: [PercentPipe],
  template: `
    <div class="consumption" [attr.data-level]="level()">
      <div class="consumption__track">
        <div class="consumption__fill" [style.width.%]="value() > 1 ? 100 : value() * 100"></div>
      </div>
      <span class="consumption__label">
        @if (value() === Infinity) {
          hors budget
        } @else {
          {{ value() | percent: '1.0-0' }}
        }
      </span>
    </div>
  `,
  styles: `
    :host {
      display: block;
    }

    .consumption {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      min-width: 9rem;

      &__track {
        flex: 1;
        height: 0.5rem;
        border-radius: 999px;
        background: var(--p-content-border-color);
        overflow: hidden;
      }

      &__fill {
        height: 100%;
        border-radius: inherit;
        background: var(--p-sky-400);
      }

      &__label {
        font-variant-numeric: tabular-nums;
        min-width: 3.25rem;
        text-align: right;
        white-space: nowrap;
      }

      &[data-level='warn'] .consumption__fill {
        background: var(--p-amber-400);
      }

      &[data-level='over'] {
        .consumption__fill {
          background: var(--p-red-500);
        }

        .consumption__label {
          color: var(--p-red-600);
          font-weight: 700;
        }
      }
    }
  `,
})
export class ConsumptionBarComponent {
  /** 1 = all of it; Infinity when money was spent without any budget. */
  readonly value = input.required<number>();
  readonly level = computed<'ok' | 'warn' | 'over'>(() => {
    if (this.value() < 0.8) return 'ok';
    return this.value() <= 1 ? 'warn' : 'over';
  });

  protected readonly Infinity = Infinity;
}
