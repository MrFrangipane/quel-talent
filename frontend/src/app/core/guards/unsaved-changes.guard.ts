import { inject } from '@angular/core';
import { CanDeactivateFn } from '@angular/router';
import { ConfirmationService } from 'primeng/api';

import { confirmDiscard } from '../utils/confirm';

/** A page holding edits that are not saved yet. */
export interface HasUnsavedChanges {
  hasUnsavedChanges(): boolean;
}

/** Asks before leaving a page with unsaved edits (closing the tab is handled by the page). */
export const unsavedChangesGuard: CanDeactivateFn<HasUnsavedChanges> = (component) => {
  if (!component.hasUnsavedChanges()) return true;
  const confirmationService = inject(ConfirmationService);
  return new Promise<boolean>((resolve) =>
    confirmDiscard(
      confirmationService,
      () => resolve(true),
      () => resolve(false),
    ),
  );
};
