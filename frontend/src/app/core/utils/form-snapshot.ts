import { signal, untracked } from '@angular/core';

/** Tells whether a form was edited since it was opened. */
export class FormSnapshot {
  private readonly initial = signal('');

  constructor(private readonly value: () => unknown) {}

  /** To call once the form holds its starting values. */
  take(): void {
    untracked(() => this.initial.set(JSON.stringify(this.value())));
  }

  /** Not a computed: some forms hold plain fields. */
  changed(): boolean {
    return JSON.stringify(this.value()) !== this.initial();
  }
}
