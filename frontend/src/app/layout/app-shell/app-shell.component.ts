import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  ActivatedRouteSnapshot,
  NavigationEnd,
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import { MenuItem } from 'primeng/api';
import { AvatarModule } from 'primeng/avatar';
import { ButtonModule } from 'primeng/button';
import { ConfirmDialogModule } from 'primeng/confirmdialog';
import { DialogModule } from 'primeng/dialog';
import { DrawerModule } from 'primeng/drawer';
import { MenuModule } from 'primeng/menu';
import { ToastModule } from 'primeng/toast';
import { filter, map } from 'rxjs';

import { APP_VERSION } from '../../../environments/version';
import { OccurrenceResponse } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { CurrentOccurrenceStore } from '../../core/current-occurrence.store';
import { LayoutService } from '../../core/layout.service';
import { PageHeaderService } from '../../core/page-header.service';
import { OccurrenceSelectorComponent } from '../../shared/components/occurrence-selector.component';
import { NAV_ITEMS, NavItem } from '../nav-items';
import { ProfileDialogComponent } from '../profile-dialog/profile-dialog.component';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';

/** Route `data.occurrenceContext` of the deepest active route. */
function usesOccurrenceContext(route: ActivatedRouteSnapshot): boolean {
  while (route.firstChild) route = route.firstChild;
  return route.data['occurrenceContext'] === true;
}

@Component({
  selector: 'app-shell',
  imports: [
    NoTouchAutofocusDirective,
    NgTemplateOutlet,
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    AvatarModule,
    ButtonModule,
    ConfirmDialogModule,
    DialogModule,
    DrawerModule,
    MenuModule,
    ToastModule,
    OccurrenceSelectorComponent,
    ProfileDialogComponent,
  ],
  templateUrl: './app-shell.component.html',
  styleUrl: './app-shell.component.scss',
})
export class AppShellComponent {
  readonly authService = inject(AuthService);
  readonly layout = inject(LayoutService);
  readonly current = inject(CurrentOccurrenceStore);
  readonly header = inject(PageHeaderService);
  private readonly router = inject(Router);

  readonly drawerVisible = signal(false);

  /**
   * The current-event bar is shown on the pages that work on one occurrence (route
   * `data.occurrenceContext`); those pages load the reference data it displays.
   */
  readonly showContext = toSignal(
    this.router.events.pipe(
      filter((event) => event instanceof NavigationEnd),
      map(() => usesOccurrenceContext(this.router.routerState.snapshot.root)),
    ),
    { initialValue: usesOccurrenceContext(this.router.routerState.snapshot.root) },
  );

  /** Hamburger menu: too narrow for the links, or for the links and the event chip. */
  readonly navCompact = computed(
    () => this.layout.isCompact() || (this.showContext() && this.layout.isBelowFullHd()),
  );

  /** Picking an occurrence completes the choice: close the picker. */
  onPickerOccurrence(occurrence: OccurrenceResponse | null): void {
    this.current.selectOccurrence(occurrence);
    if (occurrence) this.current.pickerVisible.set(false);
  }

  /** Entries the user's roles give access to (admins see everything). */
  readonly navItems = computed<NavItem[]>(() => {
    this.authService.currentUser();
    return NAV_ITEMS.filter((item) =>
      item.roles.length ? this.authService.hasAnyRole(item.roles) : this.authService.isAdmin(),
    );
  });

  readonly userLabel = computed(() => {
    const user = this.authService.currentUser();
    if (!user) return '';
    return `${user.name} ${user.surname}`.trim() || user.email;
  });

  readonly userInitials = computed(() => {
    const user = this.authService.currentUser();
    if (!user) return '';
    return (
      `${user.name.charAt(0)}${user.surname.charAt(0)}` || user.email.charAt(0)
    ).toUpperCase();
  });

  readonly userMenu = computed<MenuItem[]>(() => [
    {
      label: this.userLabel(),
      items: [
        { label: 'Déconnexion', icon: 'pi pi-sign-out', command: () => this.authService.logout() },
        { separator: true },
        // Lets users tell which release they run (e.g. when reporting a problem).
        { label: `Version ${APP_VERSION}`, icon: 'pi pi-info-circle', disabled: true },
      ],
    },
  ]);
}
