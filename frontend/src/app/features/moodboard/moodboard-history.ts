import { computed, signal } from '@angular/core';

import { BoardItem } from './moodboard-model';

/** What « Annuler » takes back. */
export type Step =
  | { readonly kind: 'added'; readonly keys: string[] }
  | { readonly kind: 'deleted'; readonly items: BoardItem[] }
  /** Moved, resized, written or coloured: as they were before. */
  | { readonly kind: 'changed'; readonly items: BoardItem[] };

const MAX_STEPS = 100;

/** What was done on the moodboard since it was loaded, the last step at the end. */
export class MoodboardHistory {
  private readonly steps = signal<Step[]>([]);
  readonly last = computed(() => this.steps().at(-1));

  remember(step: Step): void {
    this.steps.update((steps) => [...steps, step].slice(-MAX_STEPS));
  }

  removeLast(): void {
    this.steps.update((steps) => steps.slice(0, -1));
  }

  clear(): void {
    this.steps.set([]);
  }

  /** It could not be added: nothing about it is left to undo. */
  forget(key: string): void {
    this.steps.update((steps) =>
      steps
        .map((step) =>
          step.kind === 'added'
            ? { ...step, keys: step.keys.filter((other) => other !== key) }
            : { ...step, items: step.items.filter((item) => item.key !== key) },
        )
        .filter((step) => (step.kind === 'added' ? step.keys : step.items).length),
    );
  }
}
