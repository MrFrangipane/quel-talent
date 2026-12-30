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
import { EditionResponse } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { CurrentEditionStore } from '../../core/current-edition.store';
import { MAIN_TOAST } from '../../core/messages.service';
import { LayoutService } from '../../core/layout.service';
import { PageHeaderService } from '../../core/page-header.service';
import { EditionSelectorComponent } from '../../shared/components/edition-selector.component';
import { UndoToastComponent } from '../../shared/components/undo-toast.component';
import { NAV_ITEMS, NavItem } from '../nav-items';
import { ProfileDialogComponent } from '../profile-dialog/profile-dialog.component';
import { IS_TOUCH_DEVICE } from '../../shared/directives/no-touch-autofocus.directive';

/** Route `data.editionContext` of the deepest active route. */
function usesEditionContext(route: ActivatedRouteSnapshot): boolean {
  while (route.firstChild) route = route.firstChild;
  return route.data['editionContext'] === true;
}

@Component({
  selector: 'app-shell',
  imports: [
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
    EditionSelectorComponent,
    ProfileDialogComponent,
    UndoToastComponent,
  ],
  templateUrl: './app-shell.component.html',
  styleUrl: './app-shell.component.scss',
})
export class AppShellComponent {
  /** Focusing a field would pop the keyboard up. */
  readonly focusOnShow = !IS_TOUCH_DEVICE;
  readonly mainToast = MAIN_TOAST;

  readonly authService = inject(AuthService);
  readonly layout = inject(LayoutService);
  readonly current = inject(CurrentEditionStore);
  readonly header = inject(PageHeaderService);
  private readonly router = inject(Router);

  readonly drawerVisible = signal(false);

  /**
   * The current-event bar is shown on the pages that work on one edition (route
   * `data.editionContext`); those pages load the reference data it displays.
   */
  readonly showContext = toSignal(
    this.router.events.pipe(
      filter((event) => event instanceof NavigationEnd),
      map(() => usesEditionContext(this.router.routerState.snapshot.root)),
    ),
    { initialValue: usesEditionContext(this.router.routerState.snapshot.root) },
  );

  /** Picking an edition completes the choice: close the picker. */
  onPickerEdition(edition: EditionResponse | null): void {
    this.current.selectEdition(edition);
    if (edition) this.current.pickerVisible.set(false);
  }

  /** Entries the user has access to. */
  readonly navItems = computed<NavItem[]>(() =>
    NAV_ITEMS.filter((item) => this.authService.canAny(item.permissions)),
  );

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
