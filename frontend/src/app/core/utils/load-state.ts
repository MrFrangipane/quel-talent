import { DestroyRef, inject, signal, untracked } from '@angular/core';
import { Observable, Subscription } from 'rxjs';

import { apiErrorMessage } from './api-error';

/**
 * Where the loading of something shown on a page stands; `<app-load-state>` displays it.
 * Create one per thing loaded, in an injection context (a field initialiser).
 */
export class LoadState {
  private readonly _loading = signal(false);
  private readonly _loaded = signal(false);
  private readonly _error = signal<string | null>(null);

  readonly loading = this._loading.asReadonly();
  /** It arrived at least once: a refresh, even a failed one, keeps it on screen. */
  readonly loaded = this._loaded.asReadonly();
  readonly error = this._error.asReadonly();

  private request?: Subscription;

  constructor() {
    inject(DestroyRef).onDestroy(() => this.request?.unsubscribe());
  }

  /**
   * Loads, and gives the answer to `next`. The previous request is dropped: a late answer never
   * replaces a newer one. `quiet` does not show a refresh the user did not ask for (polling).
   */
  run<T>(
    source: Observable<T>,
    next: (value: T) => void,
    { fallback, quiet = false }: { fallback?: string; quiet?: boolean } = {},
  ): void {
    this.request?.unsubscribe();
    if (!quiet || !untracked(this._loaded)) {
      this._loading.set(true);
      this._error.set(null);
    }
    this.request = source.subscribe({
      next: (value) => {
        this._loading.set(false);
        this._loaded.set(true);
        this._error.set(null);
        next(value);
      },
      error: (error) => {
        this._loading.set(false);
        this._error.set(apiErrorMessage(error, fallback));
      },
    });
  }

  /** Back to nothing: what was loaded no longer applies (another edition was chosen). */
  reset(): void {
    this.request?.unsubscribe();
    this._loading.set(false);
    this._loaded.set(false);
    this._error.set(null);
  }
}
