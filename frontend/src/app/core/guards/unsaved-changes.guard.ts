import { CanDeactivateFn } from '@angular/router';

/** A page holding edits that are not saved yet. */
export interface HasUnsavedChanges {
  hasUnsavedChanges(): boolean;
}

/** Asks before leaving a page with unsaved edits (closing the tab is handled by the page). */
export const unsavedChangesGuard: CanDeactivateFn<HasUnsavedChanges> = (component) =>
  !component.hasUnsavedChanges() ||
  window.confirm('Des modifications ne sont pas enregistrées. Quitter quand même ?');
