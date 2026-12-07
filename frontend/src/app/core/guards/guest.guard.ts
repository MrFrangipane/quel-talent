import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { AuthService } from '../auth/auth.service';

export const guestGuard: CanActivateFn = () => {
  const authService = inject(AuthService);
  return authService.isAuthenticated() && authService.currentUser()
    ? inject(Router).parseUrl(authService.getDefaultRoute())
    : true;
};
