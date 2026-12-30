import { inject } from '@angular/core';
import { CanActivateFn } from '@angular/router';

import { ASSOCIATION_SLUG, leaveTo } from '../association/association-path';
import { AuthService } from '../auth/auth.service';

/** Logged in and, for the pages of an association, one of its members. */
export const authGuard: CanActivateFn = () => {
  const authService = inject(AuthService);
  if (!authService.isAuthenticated() || !authService.currentUser()) {
    authService.askLogin();
    return false;
  }
  if (ASSOCIATION_SLUG && !authService.association()) {
    leaveTo('/?refused=1', { replace: true });
    return false;
  }
  return true;
};
