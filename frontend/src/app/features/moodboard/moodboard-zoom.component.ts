import { Component, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { TooltipModule } from 'primeng/tooltip';

/** Over the canvas: the zoom, and the full screen. */
@Component({
  selector: 'app-moodboard-zoom',
  imports: [ButtonModule, TooltipModule],
  template: `
    <p-button
      icon="pi pi-minus"
      ariaLabel="Dézoomer"
      pTooltip="Dézoomer"
      tooltipPosition="bottom"
      size="small"
      severity="secondary"
      [text]="true"
      [rounded]="true"
      (onClick)="zoomOut.emit()"
    />
    <span class="percent">{{ percent() }} %</span>
    <p-button
      icon="pi pi-plus"
      ariaLabel="Zoomer"
      pTooltip="Zoomer"
      tooltipPosition="bottom"
      size="small"
      severity="secondary"
      [text]="true"
      [rounded]="true"
      (onClick)="zoomIn.emit()"
    />
    <p-button
      label="Tout voir"
      size="small"
      severity="secondary"
      [text]="true"
      [disabled]="!canShowAll()"
      (onClick)="showAll.emit()"
    />
    @if (canSelect()) {
      <p-button
        label="Voir la sélection"
        pTooltip="Voir la sélection (F)"
        tooltipPosition="bottom"
        size="small"
        severity="secondary"
        [text]="true"
        [disabled]="!hasSelection()"
        (onClick)="showSelected.emit()"
      />
    }
    <p-button
      [icon]="expanded() ? 'pi pi-window-minimize' : 'pi pi-window-maximize'"
      [ariaLabel]="expanded() ? 'Quitter le plein écran' : 'Plein écran'"
      [pTooltip]="expanded() ? 'Quitter le plein écran (Échap)' : 'Plein écran'"
      tooltipPosition="left"
      size="small"
      severity="secondary"
      [text]="true"
      [rounded]="true"
      (onClick)="expandedChange.emit(!expanded())"
    />
  `,
  styles: `
    // At the top, where a window is closed; on phones at the bottom, near the thumb.
    :host {
      position: absolute;
      right: 0.75rem;
      bottom: 0.75rem;
      display: flex;
      align-items: center;
      padding: 0.125rem;
      border: 1px solid var(--p-content-border-color);
      border-radius: 2rem;
      background: var(--p-content-background);
    }

    @media (min-width: 768px) {
      :host {
        top: 0.75rem;
        bottom: auto;
      }
    }

    .percent {
      min-width: 3rem;
      text-align: center;
      font-size: 0.875rem;
      font-variant-numeric: tabular-nums;
    }
  `,
})
export class MoodboardZoomComponent {
  readonly percent = input.required<number>();
  /** Nothing to see on an empty moodboard. */
  readonly canShowAll = input.required<boolean>();
  /** Not for those who only look. */
  readonly canSelect = input.required<boolean>();
  readonly hasSelection = input.required<boolean>();
  readonly expanded = input.required<boolean>();

  readonly zoomOut = output<void>();
  readonly zoomIn = output<void>();
  readonly showAll = output<void>();
  readonly showSelected = output<void>();
  readonly expandedChange = output<boolean>();
}
