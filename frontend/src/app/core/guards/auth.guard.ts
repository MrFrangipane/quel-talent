import { inject } from '@angular/core';
import { CanActivateFn } from '@angular/router';

import { ORGANIZATION_SLUG, leaveTo } from '../organization/organization-path';
import { AuthService } from '../auth/auth.service';

/** Logged in and, for the pages of an organization, one of its members. */
export const authGuard: CanActivateFn = () => {
  const authService = inject(AuthService);
  if (!authService.isAuthenticated() || !authService.currentUser()) {
    authService.askLogin();
    return false;
  }
  if (ORGANIZATION_SLUG && !authService.organization()) {
    leaveTo('/?refused=1', { replace: true });
    return false;
  }
  return true;
};
