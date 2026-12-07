import { Component, computed, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { MenuItem } from 'primeng/api';
import { AvatarModule } from 'primeng/avatar';
import { ButtonModule } from 'primeng/button';
import { ConfirmDialogModule } from 'primeng/confirmdialog';
import { DrawerModule } from 'primeng/drawer';
import { MenuModule } from 'primeng/menu';
import { ToastModule } from 'primeng/toast';

import { AuthService } from '../../core/auth/auth.service';
import { LayoutService } from '../../core/layout.service';
import { NAV_ITEMS, NavItem } from '../nav-items';
import { ProfileDialogComponent } from '../profile-dialog/profile-dialog.component';

@Component({
  selector: 'app-shell',
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    AvatarModule,
    ButtonModule,
    ConfirmDialogModule,
    DrawerModule,
    MenuModule,
    ToastModule,
    ProfileDialogComponent,
  ],
  templateUrl: './app-shell.component.html',
  styleUrl: './app-shell.component.scss',
})
export class AppShellComponent {
  readonly authService = inject(AuthService);
  readonly layout = inject(LayoutService);

  readonly drawerVisible = signal(false);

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
      ],
    },
  ]);
}
