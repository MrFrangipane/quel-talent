import { computed, inject, Injectable, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, switchMap, tap } from 'rxjs';

import { AuthClient, LoginRequest, Role, UserResponse } from '../api/api-client';

const TOKEN_KEY = 'access_token';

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
    return this.authClient.login(new LoginRequest({ email, password })).pipe(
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
    this.router.navigate(['/login']);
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
