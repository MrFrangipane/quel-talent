import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { Role } from '../api/api-client';
import { AuthService } from '../auth/auth.service';

/** Route `data.roles`: the user needs any of them (admins always pass). */
export const roleGuard: CanActivateFn = (route) => {
  const authService = inject(AuthService);
  const roles = (route.data['roles'] ?? []) as Role[];
  return roles.length === 0 || authService.hasAnyRole(roles)
    ? true
    : inject(Router).parseUrl(authService.getDefaultRoute());
};

export const adminGuard: CanActivateFn = () => {
  const authService = inject(AuthService);
  return authService.isAdmin() ? true : inject(Router).parseUrl(authService.getDefaultRoute());
};
