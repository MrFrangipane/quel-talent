import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { Permission } from '../api/api-client';
import { AuthService } from '../auth/auth.service';

/** Needs one of the route's `data.permissions`; without any, nobody passes. */
export const permissionGuard: CanActivateFn = (route) => {
  const authService = inject(AuthService);
  const permissions = (route.data['permissions'] ?? []) as Permission[];
  return authService.canAny(permissions)
    ? true
    : inject(Router).parseUrl(authService.getDefaultRoute());
};
