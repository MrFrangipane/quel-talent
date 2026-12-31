import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, throwError } from 'rxjs';

import { ORGANIZATION_SLUG } from '../organization/organization-path';
import { AuthService } from '../auth/auth.service';
import { PAGE_ID } from '../utils/page-id';

/** Says who is asking, from which page, and about which organization. */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const authService = inject(AuthService);
  const token = authService.getToken();
  const headers: Record<string, string> = { 'X-Page': PAGE_ID };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (ORGANIZATION_SLUG) headers['X-Organization'] = ORGANIZATION_SLUG;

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
