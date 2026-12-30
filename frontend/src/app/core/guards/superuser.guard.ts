import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { AuthService } from '../auth/auth.service';

export const superuserGuard: CanActivateFn = () =>
  inject(AuthService).currentUser()?.is_superuser ? true : inject(Router).parseUrl('/');
