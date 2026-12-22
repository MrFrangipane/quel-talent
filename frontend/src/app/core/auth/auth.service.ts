import { computed, inject, Injectable, signal } from '@angular/core';
import { Router } from '@angular/router';
import { map, Observable, switchMap, tap, throwError } from 'rxjs';

import {
  AuthClient,
  CodeLoginRequest,
  LoginRequest,
  Role,
  TokenResponse,
  UserResponse,
} from '../api/api-client';

const TOKEN_KEY = 'access_token';
const OAUTH_STATE_KEY = 'oauth_state';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly authClient = inject(AuthClient);
  private readonly router = inject(Router);

  readonly currentUser = signal<UserResponse | null>(null);
  readonly isAdmin = computed(() => this.hasRole(Role.Admin));
  readonly isAccountant = computed(() => this.hasRole(Role.Accountant));
  readonly isStaff = computed(() => this.hasRole(Role.Staff));
  readonly needsProfile = computed(() => {
    const user = this.currentUser();
    return !!user && (!user.name || !user.surname);
  });

  getToken(): string | null {
    return localStorage.getItem(TOKEN_KEY);
  }

  login(email: string, password: string): Observable<UserResponse> {
    return this.startSession(this.authClient.login(new LoginRequest({ email, password })));
  }

  /** Leaves the app for Google's sign-in (Auth0, or the API's mock consent page in development). */
  startGoogleLogin(): Observable<void> {
    const bytes = crypto.getRandomValues(new Uint8Array(24));
    const state = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
    sessionStorage.setItem(OAUTH_STATE_KEY, state);
    return this.authClient
      .get_google_authorize_url(state)
      .pipe(map((response) => window.location.assign(response.url)));
  }

  /** Called on /login/callback with the query parameters the identity provider sent back. */
  completeGoogleLogin(code: string, state: string): Observable<UserResponse> {
    const expectedState = sessionStorage.getItem(OAUTH_STATE_KEY);
    sessionStorage.removeItem(OAUTH_STATE_KEY);
    if (!expectedState || state !== expectedState) {
      return throwError(() => new Error('Connexion Google expirée, veuillez réessayer'));
    }
    this.clearSession(); // a stale token would make the interceptor bounce this request to /login
    return this.startSession(this.authClient.login_with_code(new CodeLoginRequest({ code })));
  }

  private startSession(token$: Observable<TokenResponse>): Observable<UserResponse> {
    return token$.pipe(
      tap((token) => localStorage.setItem(TOKEN_KEY, token.access_token)),
      switchMap(() => this.loadCurrentUser()),
    );
  }

  loadCurrentUser(): Observable<UserResponse> {
    return this.authClient.get_me().pipe(tap((user) => this.currentUser.set(user)));
  }

  clearSession(): void {
    localStorage.removeItem(TOKEN_KEY);
    this.currentUser.set(null);
  }

  logout(): void {
    this.clearSession();
    // Replaces the page left: back from the login page must not reopen a signed-in page.
    this.router.navigate(['/login'], { replaceUrl: true });
  }

  isAuthenticated(): boolean {
    const token = this.getToken();
    if (!token) return false;
    try {
      const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
      return typeof payload.exp === 'number' && payload.exp * 1000 > Date.now();
    } catch {
      return false;
    }
  }

  /** Admins pass every role check, like on the backend. */
  hasRole(role: Role): boolean {
    const roles = this.currentUser()?.roles ?? [];
    return roles.includes(Role.Admin) || roles.includes(role);
  }

  hasAnyRole(roles: Role[]): boolean {
    return roles.some((role) => this.hasRole(role));
  }

  getDefaultRoute(): string {
    if (!this.isAuthenticated()) return '/login';
    if (this.isStaff()) return '/my-expenses';
    if (this.isAccountant()) return '/review-expenses';
    if (this.isAdmin()) return '/admin';
    return '/pending-access';
  }
}
