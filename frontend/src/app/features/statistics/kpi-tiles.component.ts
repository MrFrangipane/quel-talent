import { Component, computed, input } from '@angular/core';
import { TooltipModule } from 'primeng/tooltip';

import { buildKpis } from './kpis';
import { Totals } from './statistics-model';

/** Headline numbers, compared with the season before. */
@Component({
  selector: 'app-kpi-tiles',
  imports: [TooltipModule],
  host: { class: 'block' },
  template: `
    <div class="kpi-grid">
      @for (kpi of kpis(); track kpi.label) {
        <div class="panel kpi" [pTooltip]="kpi.hint" tooltipPosition="top">
          <span class="kpi-label">{{ kpi.label }}</span>
          <span
            class="kpi-value"
            [class.text-green-600]="kpi.tone === 'positive'"
            [class.text-red-600]="kpi.tone === 'negative'"
            >{{ kpi.value }}</span
          >
          @if (kpi.delta; as delta) {
            <span class="kpi-delta">
              <i
                class="pi"
                [class.pi-arrow-up]="delta.direction === 'up'"
                [class.pi-arrow-down]="delta.direction === 'down'"
                [class.pi-equals]="delta.direction === 'flat'"
              ></i>
              {{ delta.text }} vs {{ previousLabel() }}
            </span>
          }
        </div>
      }
    </div>
  `,
  styles: `
    .panel {
      background: var(--p-content-background);
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-content-border-radius, 6px);
      padding: 1rem;
    }

    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 9rem), 1fr));
      gap: 0.75rem;
    }

    .kpi {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      min-width: 0;
    }

    .kpi-label {
      color: var(--p-text-muted-color);
      font-size: 0.875rem;
    }

    .kpi-value {
      font-size: 1.6rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      line-height: 1.2;
    }

    .kpi-delta {
      color: var(--p-text-muted-color);
      font-size: 0.8rem;
      font-variant-numeric: tabular-nums;

      .pi {
        font-size: 0.7rem;
      }
    }
  `,
})
export class KpiTilesComponent {
  readonly totals = input.required<Totals>();
  readonly previous = input<Totals | null>(null);
  /** Season compared with. */
  readonly previousLabel = input<string>();
  readonly kpis = computed(() => buildKpis(this.totals(), this.previous()));
}
