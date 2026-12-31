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
import { Menu, MenuModule } from 'primeng/menu';
import { ToastModule } from 'primeng/toast';
import { TooltipModule } from 'primeng/tooltip';
import { filter, map } from 'rxjs';

import { APP_VERSION } from '../../../environments/version';
import { EditionResponse, PlanningClient } from '../../core/api/api-client';
import {
  ORGANIZATION_SLUG,
  organizationPath,
  leaveTo,
} from '../../core/organization/organization-path';
import { BrandingService } from '../../core/organization/branding.service';
import { AuthService } from '../../core/auth/auth.service';
import { HELP_URL, HelpTabs, helpUrl } from '../../core/help';
import { CurrentEditionStore } from '../../core/current-edition.store';
import { MAIN_TOAST } from '../../core/messages.service';
import { LayoutService } from '../../core/layout.service';
import { PageHeaderService } from '../../core/page-header.service';
import { EditionSelectorComponent } from '../../shared/components/edition-selector.component';
import { SandboxBannerComponent } from '../../shared/components/sandbox-banner.component';
import { UndoToastComponent } from '../../shared/components/undo-toast.component';
import { NAV_ITEMS, NavItem } from '../nav-items';
import { ProfileDialogComponent } from '../profile-dialog/profile-dialog.component';
import { IS_TOUCH_DEVICE } from '../../shared/directives/no-touch-autofocus.directive';

/** What the page being shown says about itself in its route. */
interface PageData {
  /** It works on one edition. */
  editionContext?: boolean;
  /** Its page of the help (see core/help.ts). */
  help?: string;
  /** Those of its tabs: one of them comes before `help`. */
  helpTabs?: HelpTabs;
}

function pageData(route: ActivatedRouteSnapshot): PageData {
  while (route.firstChild) route = route.firstChild;
  const data: PageData = route.data;
  const tab = data.helpTabs && route.queryParamMap.get(data.helpTabs.param);
  return { ...data, help: (tab && data.helpTabs?.pages[tab]) || data.help };
}

@Component({
  selector: 'app-shell',
  imports: [
    TooltipModule,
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
    SandboxBannerComponent,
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
  readonly branding = inject(BrandingService);
  readonly layout = inject(LayoutService);
  readonly current = inject(CurrentEditionStore);
  readonly header = inject(PageHeaderService);
  private readonly router = inject(Router);
  private readonly planningClient = inject(PlanningClient);

  readonly drawerVisible = signal(false);

  private readonly page = toSignal(
    this.router.events.pipe(
      filter((event) => event instanceof NavigationEnd),
      map(() => pageData(this.router.routerState.snapshot.root)),
    ),
    { initialValue: pageData(this.router.routerState.snapshot.root) },
  );

  /**
   * The current-event bar is shown on the pages that work on one edition (route
   * `data.editionContext`); those pages load the reference data it displays.
   */
  readonly showContext = computed(() => this.page().editionContext === true);

  /** The help about this page. The user menu opens the whole of it, except on phones. */
  readonly pageHelpUrl = computed(() => {
    const { help } = this.page();
    return help ? helpUrl(help) : null;
  });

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

  /** The others the user is a member of: opening one loads the app again, with its data only. */
  private readonly otherOrganizations = computed<MenuItem[]>(() =>
    (this.authService.currentUser()?.organizations ?? [])
      .filter((item) => item.slug !== ORGANIZATION_SLUG)
      .map((item) => ({
        label: this.withTodo(item.name, this.todoCounts().get(item.slug)),
        // Inline: the menu is out of the reach of this component's styles.
        icon: 'flex-shrink-0',
        iconStyle: {
          width: '1.5rem',
          height: '1.5rem',
          background: `url("${item.logo_url}") center / contain no-repeat`,
        },
        command: () => leaveTo(organizationPath(item.slug)),
      })),
  );

  /** How much is to do in each organization, by slug. */
  private readonly todoCounts = signal(new Map<string, number>());

  constructor() {
    this.loadTodoCounts();
  }

  private withTodo(name: string, count = 0): string {
    return count ? `${name} · ${count} à faire` : name;
  }

  toggleUserMenu(menu: Menu, event: Event): void {
    if (!menu.visible) this.loadTodoCounts();
    menu.toggle(event);
  }

  /** The names are enough to change organization: a failure shows nothing, and the next opening tries again. */
  private loadTodoCounts(): void {
    if (!this.otherOrganizations().length) return;
    this.planningClient.get_my_todo_counts().subscribe({
      next: (counts) =>
        this.todoCounts.set(new Map(counts.map(({ slug, count }) => [slug, count]))),
      error: () => undefined,
    });
  }

  readonly userMenu = computed<MenuItem[]>(() => [
    ...(this.otherOrganizations().length
      ? [{ label: "Changer d'organisation", items: this.otherOrganizations() }]
      : []),
    {
      label: this.userLabel(),
      items: [
        ...(this.authService.currentUser()?.is_superuser
          ? [
              {
                label: 'Gérer les organisations',
                icon: 'pi pi-building',
                command: () => leaveTo('/organizations'),
              },
            ]
          : []),
        {
          label: 'Aide',
          icon: 'pi pi-question-circle',
          url: (this.layout.isMobile() && this.pageHelpUrl()) || HELP_URL,
          target: '_blank',
        },
        { label: 'Déconnexion', icon: 'pi pi-sign-out', command: () => this.authService.logout() },
        { separator: true },
        // Lets users tell which release they run (e.g. when reporting a problem).
        { label: `Version ${APP_VERSION}`, icon: 'pi pi-info-circle', disabled: true },
      ],
    },
  ]);
}
