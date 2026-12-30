import { computed, inject, Injectable, signal } from '@angular/core';
import { map, Observable, switchMap, tap, throwError } from 'rxjs';

import {
  AuthClient,
  CodeLoginRequest,
  LoginRequest,
  MeResponse,
  MyOrganizationResponse,
  Permission,
  TokenResponse,
} from '../api/api-client';
import { ORGANIZATION_SLUG, leaveTo } from '../organization/organization-path';
import { HOME_PERMISSIONS } from './home-permissions';

const TOKEN_KEY = 'access_token';
const OAUTH_STATE_KEY = 'oauth_state';
/** The page to open once logged in. For the tab: it is still there after Google's pages. */
const AFTER_LOGIN_KEY = 'after_login';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly authClient = inject(AuthClient);

  readonly currentUser = signal<MeResponse | null>(null);
  /** The one of the address; null for someone who may not open it, and out of any organization. */
  readonly organization = computed<MyOrganizationResponse | null>(
    () => this.currentUser()?.organizations.find((item) => item.slug === ORGANIZATION_SLUG) ?? null,
  );
  readonly needsProfile = computed(() => {
    const user = this.currentUser();
    return !!user && (!user.name || !user.surname);
  });

  getToken(): string | null {
    return localStorage.getItem(TOKEN_KEY);
  }

  login(email: string, password: string): Observable<MeResponse> {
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
  completeGoogleLogin(code: string, state: string): Observable<MeResponse> {
    const expectedState = sessionStorage.getItem(OAUTH_STATE_KEY);
    sessionStorage.removeItem(OAUTH_STATE_KEY);
    if (!expectedState || state !== expectedState) {
      return throwError(() => new Error('Connexion Google expirée, veuillez réessayer'));
    }
    this.clearSession(); // a stale token would make the interceptor bounce this request to /login
    return this.startSession(this.authClient.login_with_code(new CodeLoginRequest({ code })));
  }

  private startSession(token$: Observable<TokenResponse>): Observable<MeResponse> {
    return token$.pipe(
      tap((token) => localStorage.setItem(TOKEN_KEY, token.access_token)),
      switchMap(() => this.loadCurrentUser()),
    );
  }

  loadCurrentUser(): Observable<MeResponse> {
    return this.authClient.get_me().pipe(tap((user) => this.currentUser.set(user)));
  }

  clearSession(): void {
    localStorage.removeItem(TOKEN_KEY);
    this.currentUser.set(null);
  }

  logout(): void {
    this.clearSession();
    // Replaces the page left: back from the login page must not reopen a signed-in page.
    leaveTo('/login', { replace: true });
  }

  /** To the login page, then back to `path` (by default, the page being opened). */
  askLogin(path = window.location.pathname + window.location.search): void {
    sessionStorage.setItem(AFTER_LOGIN_KEY, path);
    this.logout();
  }

  /** Where to go once logged in: what was asked before, or `/`, which finds the organization. */
  continueAfterLogin(): void {
    const path = sessionStorage.getItem(AFTER_LOGIN_KEY) ?? '/';
    sessionStorage.removeItem(AFTER_LOGIN_KEY);
    leaveTo(path, { replace: true });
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

  /** What the user may do in this organization, as decided by the backend from their roles there. */
  can(permission: Permission): boolean {
    return this.organization()?.permissions.includes(permission) ?? false;
  }

  canAny(permissions: Permission[]): boolean {
    return permissions.some((permission) => this.can(permission));
  }

  /** The first page of the organization the user has access to. */
  getDefaultRoute(): string {
    if (this.canAny(HOME_PERMISSIONS)) return '/home';
    if (this.can(Permission.Review_expenses)) return '/review-expenses';
    if (this.can(Permission.Manage_configuration)) return '/admin';
    return '/pending-access';
  }
}
