import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, throwError } from 'rxjs';

import { ASSOCIATION_SLUG } from '../association/association-path';
import { AuthService } from '../auth/auth.service';

/** Says who is asking, and about which association. */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const authService = inject(AuthService);
  const token = authService.getToken();
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (ASSOCIATION_SLUG) headers['X-Association'] = ASSOCIATION_SLUG;

  return next(req.clone({ setHeaders: headers })).pipe(
    catchError((error: unknown) => {
      // Only for a session that ends while it is used. One already over when the app starts just
      // leaves nobody logged in: the public pages still open, the guards ask for the others.
      const expired = error instanceof HttpErrorResponse && error.status === 401;
      if (expired && authService.currentUser()) {
        authService.askLogin();
      }
      return throwError(() => error);
    }),
  );
};
