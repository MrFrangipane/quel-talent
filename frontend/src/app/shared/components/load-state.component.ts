import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, contentChild, input, output, TemplateRef } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { MessageModule } from 'primeng/message';

import { LoadState } from '../../core/utils/load-state';

/** What the content looks like, for the placeholders shown before it. */
export type LoadShape =
  | 'table'
  | 'filtered-table'
  | 'list'
  | 'grid'
  | 'chart'
  | 'dashboard'
  | 'figures-table'
  | 'block'
  | 'text';

/** What each shape is drawn with, from top to bottom. */
const SHAPES: Record<
  LoadShape,
  ('controls' | 'rows' | 'cards' | 'tiles' | 'figures' | 'chart' | 'lines')[]
> = {
  table: ['rows'],
  'filtered-table': ['controls', 'rows'],
  list: ['cards'],
  grid: ['tiles'],
  chart: ['lines', 'chart'],
  dashboard: ['figures', 'chart', 'rows'],
  'figures-table': ['figures', 'rows'],
  block: ['chart'],
  text: ['lines'],
};

/** Widths of the names in the rows (%): real ones are not all as long. */
const NAMES = [55, 70, 45, 62, 50, 74, 58, 48];

/**
 * The one way to wait for a page's content: placeholders the first time, a thin bar above the
 * content when it is refreshed, and a message with « Réessayer » when it could not be loaded.
 * The content goes in an `<ng-template>`: it is only created once loaded, so it never shows
 * a zero or « Aucun… » that is not true yet. Classes on the element lay the content out.
 */
@Component({
  selector: 'app-load-state',
  imports: [NgTemplateOutlet, ButtonModule, MessageModule],
  template: `
    @if (refreshing()) {
      <div class="bar" role="progressbar" aria-label="Actualisation"></div>
    }
    @if (error(); as message) {
      <p-message severity="error" styleClass="w-full">
        <div class="flex flex-wrap align-items-center gap-3">
          <span>{{ message }}</span>
          <p-button
            label="Réessayer"
            icon="pi pi-refresh"
            size="small"
            severity="secondary"
            (onClick)="retry.emit()"
          />
        </div>
      </p-message>
    }
    @if (pending()) {
      <div class="placeholders" role="status" aria-label="Chargement">
        @for (part of parts(); track part) {
          @switch (part) {
            @case ('controls') {
              <div class="controls">
                @for (width of [6, 7, 5]; track $index) {
                  <span class="line" [style.width.rem]="width"></span>
                }
              </div>
              <div class="controls">
                @for (width of [10, 11, 11, 13]; track $index) {
                  <span class="control" [style.width.rem]="width"></span>
                }
              </div>
            }
            @case ('rows') {
              <div class="panel">
                @for (name of names; track $index) {
                  <div class="row">
                    <span class="row__name">
                      <span class="line" [style.width.%]="name"></span>
                      <span class="line line--small" [style.width.%]="name + 15"></span>
                    </span>
                    <span class="line row__more"></span>
                    <span class="line row__more"></span>
                    <span class="line row__end"></span>
                  </div>
                }
              </div>
            }
            @case ('cards') {
              @for (name of names.slice(0, 4); track $index) {
                <div class="panel card">
                  <span class="line" [style.width.%]="name / 2"></span>
                  <span class="line line--small" [style.width.%]="name / 1.5"></span>
                </div>
              }
            }
            @case ('tiles') {
              <div class="tiles">
                @for (name of names.slice(0, 4); track $index) {
                  <div class="panel">
                    <div class="picture"></div>
                    <div class="card"><span class="line" [style.width.%]="name"></span></div>
                  </div>
                }
              </div>
            }
            @case ('figures') {
              <div class="tiles">
                @for (name of names.slice(0, 4); track $index) {
                  <div class="panel card">
                    <span class="line line--small" [style.width.%]="name / 1.5"></span>
                    <span class="line line--large" [style.width.%]="name"></span>
                  </div>
                }
              </div>
            }
            @case ('chart') {
              <div class="panel chart"></div>
            }
            @case ('lines') {
              @for (name of names.slice(0, 3); track $index) {
                <span class="line" [style.width.%]="name / 1.5"></span>
              }
            }
          }
        }
      </div>
    } @else if (visible()) {
      <ng-container [ngTemplateOutlet]="content() ?? null" />
    }
  `,
  styles: `
    :host {
      display: block;
      position: relative;
      min-width: 0;
    }
    /* Elsewhere the gap of the layout is enough. */
    :host(:not(.flex)) p-message:not(:last-child) {
      display: block;
      margin-bottom: 0.75rem;
    }
    /* Over the content rather than before it: a refresh moves nothing. */
    .bar {
      position: absolute;
      z-index: 1;
      top: -0.375rem;
      left: 0;
      right: 0;
      height: 0.1875rem;
      overflow: hidden;
      border-radius: 1rem;
      background: var(--p-content-border-color);
      animation: appear 0.2s 0.2s both;
    }
    .bar::after {
      content: '';
      position: absolute;
      inset: 0;
      width: 40%;
      border-radius: inherit;
      background: var(--p-primary-color);
      animation: slide 1.2s ease-in-out infinite;
    }
    /* A quick answer shows no placeholder at all, instead of a flash. */
    .placeholders {
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
      width: 100%;
      animation:
        appear 0.25s 0.3s both,
        breathe 1.8s 0.55s ease-in-out infinite;
    }
    .panel {
      overflow: hidden;
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-content-border-radius);
      background: var(--p-content-background);
    }
    .line {
      display: block;
      max-width: 100%;
      height: 0.75rem;
      border-radius: 1rem;
      background: var(--p-content-border-color);
    }
    .line--small {
      height: 0.5rem;
      opacity: 0.7;
    }
    .line--large {
      height: 1.5rem;
    }
    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }
    .control {
      max-width: 100%;
      height: 2rem;
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-content-border-radius);
      background: var(--p-content-background);
    }
    .row {
      display: flex;
      align-items: center;
      gap: 1.5rem;
      height: 3.5rem;
      padding: 0 1rem;
    }
    .row + .row {
      border-top: 1px solid var(--p-content-border-color);
    }
    .row__name {
      display: flex;
      flex: 2;
      flex-direction: column;
      gap: 0.5rem;
    }
    .row__more {
      display: none;
      flex: 1;
    }
    .row__end {
      width: 3rem;
    }
    @media (min-width: 768px) {
      .row__more {
        display: block;
      }
    }
    .card {
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
      padding: 1rem;
    }
    .tiles {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
      gap: 0.75rem;
    }
    .picture {
      height: 6rem;
      background: var(--p-content-border-color);
      opacity: 0.6;
    }
    .chart {
      height: 14rem;
    }
    @keyframes breathe {
      50% {
        opacity: 0.55;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .placeholders {
        animation: appear 0.25s 0.3s both;
      }
    }
    @keyframes appear {
      from {
        opacity: 0;
      }
    }
    @keyframes slide {
      from {
        transform: translateX(-100%);
      }
      to {
        transform: translateX(250%);
      }
    }
    @media print {
      .bar {
        display: none;
      }
    }
  `,
})
export class LoadStateComponent {
  /** Several when the content needs them all. */
  readonly state = input.required<LoadState | LoadState[]>();
  readonly shape = input<LoadShape>('list');
  /** Shows what did load: one failure does not hide the rest. The content checks what it has. */
  readonly partial = input(false);
  /** « Réessayer » */
  readonly retry = output<void>();

  protected readonly content = contentChild(TemplateRef);

  private readonly states = computed(() => [this.state()].flat());
  protected readonly error = computed(
    () =>
      this.states()
        .map((state) => state.error())
        .find((error) => error !== null) ?? null,
  );
  protected readonly pending = computed(() =>
    this.states().some((state) => state.loading() && !state.loaded()),
  );
  protected readonly visible = computed(() =>
    this.partial()
      ? this.states().some((state) => state.loaded())
      : this.states().every((state) => state.loaded()),
  );
  protected readonly refreshing = computed(
    () => !this.pending() && this.visible() && this.states().some((state) => state.loading()),
  );

  protected readonly names = NAMES;
  protected readonly parts = computed(() => SHAPES[this.shape()]);
}
