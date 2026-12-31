import { inject } from '@angular/core';
import { Router, Routes } from '@angular/router';

import { Permission } from './core/api/api-client';
import { ADMIN_PERMISSIONS, ADMIN_TABS } from './features/admin/admin-tabs';
import { HelpTabs } from './core/help';
import { permissionGuard } from './core/guards/permission.guard';
import { HOME_PERMISSIONS } from './core/auth/home-permissions';
import { authGuard } from './core/guards/auth.guard';
import { guestGuard } from './core/guards/guest.guard';
import { superuserGuard } from './core/guards/superuser.guard';
import { unsavedChangesGuard } from './core/guards/unsaved-changes.guard';
import { WIDGETS } from './features/event-dashboard/dashboard-widgets';
import { AppShellComponent } from './layout/app-shell/app-shell.component';

const dashboardHelp: HelpTabs = {
  param: 'dashboard_widget',
  pages: Object.fromEntries(WIDGETS.map((widget) => [widget.id, widget.help])),
};
const adminHelp: HelpTabs = {
  param: 'tab',
  pages: Object.fromEntries(ADMIN_TABS.map((tab) => [tab.value, tab.help])),
};

/** Those of no organization: with an account or not. */
export const globalRoutes: Routes = [
  {
    path: 'login/callback',
    loadComponent: () =>
      import('./features/login/login-callback.component').then((m) => m.LoginCallbackComponent),
  },
  {
    path: 'login',
    canActivate: [guestGuard],
    loadComponent: () => import('./features/login/login.component').then((m) => m.LoginComponent),
  },
  {
    // Same public URL as the legacy app: links already sent by email keep working.
    path: 'expense-report/survey/:slug',
    loadComponent: () =>
      import('./features/public-survey/public-survey.component').then(
        (m) => m.PublicSurveyComponent,
      ),
  },
  {
    // Linked from every campaign email: no account needed.
    path: 'unsubscribe/:token',
    loadComponent: () =>
      import('./features/unsubscribe/unsubscribe.component').then((m) => m.UnsubscribeComponent),
  },
  {
    // Shared by the admins of an organization: opens without an account, then asks for one.
    path: 'join/:secret',
    loadComponent: () => import('./features/join/join.component').then((m) => m.JoinComponent),
  },
  {
    path: 'organizations',
    canActivate: [authGuard, superuserGuard],
    loadComponent: () =>
      import('./features/superuser/superuser.component').then((m) => m.SuperuserComponent),
  },
  {
    path: '',
    pathMatch: 'full',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./features/choose-organization/choose-organization.component').then(
        (m) => m.ChooseOrganizationComponent,
      ),
  },
  { path: '**', redirectTo: '' },
];

/** Those of one organization: their addresses start with `/a/<slug>`. */
export const organizationRoutes: Routes = [
  {
    path: '',
    component: AppShellComponent,
    canActivate: [authGuard],
    children: [
      {
        path: 'home',
        canActivate: [permissionGuard],
        data: {
          permissions: HOME_PERMISSIONS,
          help: 'getting-started#home',
          helpTabs: { param: 'tab', pages: { expenses: 'expenses-and-incomes#follow' } },
        },
        loadComponent: () => import('./features/home/home.component').then((m) => m.HomeComponent),
      },
      {
        path: 'planning/:editionId/print',
        canActivate: [permissionGuard],
        data: { permissions: [Permission.Read_events], help: 'planning#print' },
        loadComponent: () =>
          import('./features/planning/print/planning-print.component').then(
            (m) => m.PlanningPrintComponent,
          ),
      },
      {
        path: 'submit-expense',
        canActivate: [permissionGuard],
        data: {
          permissions: [Permission.Submit_expenses],
          editionContext: true,
          help: 'expenses-and-incomes#expense',
        },
        loadComponent: () =>
          import('./features/submit-expense/submit-expense.component').then(
            (m) => m.SubmitExpenseComponent,
          ),
      },
      {
        path: 'submit-income',
        canActivate: [permissionGuard],
        data: {
          permissions: [Permission.Manage_incomes],
          editionContext: true,
          help: 'expenses-and-incomes#income',
        },
        loadComponent: () =>
          import('./features/submit-income/submit-income.component').then(
            (m) => m.SubmitIncomeComponent,
          ),
      },
      {
        path: 'statistics',
        canActivate: [permissionGuard],
        data: { permissions: [Permission.Read_budgets], help: 'budgets#statistics' },
        loadComponent: () =>
          import('./features/statistics/statistics.component').then((m) => m.StatisticsComponent),
      },
      {
        path: 'review-expenses',
        canActivate: [permissionGuard],
        data: {
          permissions: [Permission.Review_expenses],
          editionContext: true,
          help: 'expenses-and-incomes#review',
        },
        loadComponent: () =>
          import('./features/review-expenses/review-expenses.component').then(
            (m) => m.ReviewExpensesComponent,
          ),
      },
      {
        path: 'event-dashboard',
        canActivate: [permissionGuard],
        data: {
          permissions: [Permission.Read_events],
          editionContext: true,
          help: 'events',
          helpTabs: dashboardHelp,
        },
        loadComponent: () =>
          import('./features/event-dashboard/event-dashboard.component').then(
            (m) => m.EventDashboardComponent,
          ),
      },
      {
        path: 'mailing',
        canActivate: [permissionGuard],
        data: { permissions: [Permission.Manage_mailing] },
        children: [
          {
            // The campaigns of an edition are a tab of "Gérer un évènement".
            path: '',
            pathMatch: 'full',
            redirectTo: () =>
              inject(Router).createUrlTree(['/event-dashboard'], {
                queryParams: { dashboard_widget: 'mailing' },
              }),
          },
          {
            // The templates are shared by every edition: listed in Configuration › Emails.
            path: 'templates',
            pathMatch: 'full',
            redirectTo: () =>
              inject(Router).createUrlTree(['/admin'], { queryParams: { tab: 'emails' } }),
          },
          {
            // `new` or a template id
            path: 'templates/:id',
            data: { help: 'emails#templates' },
            canDeactivate: [unsavedChangesGuard],
            loadComponent: () =>
              import('./features/mailing/templates/template-editor.component').then(
                (m) => m.TemplateEditorComponent,
              ),
          },
          {
            path: 'new',
            data: { editionContext: true, help: 'emails#send' },
            loadComponent: () =>
              import('./features/mailing/send/mail-send.component').then(
                (m) => m.MailSendComponent,
              ),
          },
          {
            path: 'campaigns/:id',
            data: { help: 'emails#follow' },
            loadComponent: () =>
              import('./features/mailing/campaign/campaign-detail.component').then(
                (m) => m.CampaignDetailComponent,
              ),
          },
        ],
      },
      {
        path: 'admin',
        canActivate: [permissionGuard],
        data: { permissions: ADMIN_PERMISSIONS, help: 'settings', helpTabs: adminHelp },
        loadComponent: () =>
          import('./features/admin/admin.component').then((m) => m.AdminComponent),
      },
      {
        path: 'pending-access',
        data: { help: 'getting-started#join' },
        loadComponent: () =>
          import('./features/pending-access/pending-access.component').then(
            (m) => m.PendingAccessComponent,
          ),
      },
      {
        path: '',
        pathMatch: 'full',
        loadComponent: () =>
          import('./layout/home-redirect.component').then((m) => m.HomeRedirectComponent),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
