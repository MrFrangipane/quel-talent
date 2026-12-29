import { inject } from '@angular/core';
import { Router, UrlTree } from '@angular/router';
import { Routes } from '@angular/router';

function dashboardWidget(widget: string): UrlTree {
  return inject(Router).createUrlTree(['/event-dashboard'], {
    queryParams: { dashboard_widget: widget },
  });
}

import { Permission } from './core/api/api-client';
import { ADMIN_PERMISSIONS } from './features/admin/admin-tabs';
import { permissionGuard } from './core/guards/permission.guard';
import { HOME_PERMISSIONS } from './core/auth/home-permissions';
import { authGuard } from './core/guards/auth.guard';
import { guestGuard } from './core/guards/guest.guard';
import { unsavedChangesGuard } from './core/guards/unsaved-changes.guard';
import { AppShellComponent } from './layout/app-shell/app-shell.component';

export const routes: Routes = [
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
    path: '',
    component: AppShellComponent,
    canActivate: [authGuard],
    children: [
      {
        path: 'home',
        canActivate: [permissionGuard],
        data: { permissions: HOME_PERMISSIONS },
        loadComponent: () => import('./features/home/home.component').then((m) => m.HomeComponent),
      },
      {
        // Now a tab of the home page: saved links keep working.
        path: 'my-expenses',
        redirectTo: () =>
          inject(Router).createUrlTree(['/home'], { queryParams: { tab: 'expenses' } }),
      },
      {
        path: 'planning/:occurrenceId/print',
        canActivate: [permissionGuard],
        data: { permissions: [Permission.Read_events] },
        loadComponent: () =>
          import('./features/planning/print/planning-print.component').then(
            (m) => m.PlanningPrintComponent,
          ),
      },
      {
        path: 'submit-expense',
        canActivate: [permissionGuard],
        data: { permissions: [Permission.Submit_expenses], occurrenceContext: true },
        loadComponent: () =>
          import('./features/submit-expense/submit-expense.component').then(
            (m) => m.SubmitExpenseComponent,
          ),
      },
      {
        path: 'submit-income',
        canActivate: [permissionGuard],
        data: { permissions: [Permission.Manage_incomes], occurrenceContext: true },
        loadComponent: () =>
          import('./features/submit-income/submit-income.component').then(
            (m) => m.SubmitIncomeComponent,
          ),
      },
      {
        path: 'statistics',
        canActivate: [permissionGuard],
        data: { permissions: [Permission.Read_budgets] },
        loadComponent: () =>
          import('./features/statistics/statistics.component').then((m) => m.StatisticsComponent),
      },
      {
        path: 'review-expenses',
        canActivate: [permissionGuard],
        data: { permissions: [Permission.Review_expenses], occurrenceContext: true },
        loadComponent: () =>
          import('./features/review-expenses/review-expenses.component').then(
            (m) => m.ReviewExpensesComponent,
          ),
      },
      {
        path: 'event-dashboard',
        canActivate: [permissionGuard],
        data: { permissions: [Permission.Read_events], occurrenceContext: true },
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
            // Campaigns and invitees live in "Gérer un évènement" (old links land there).
            path: '',
            pathMatch: 'full',
            redirectTo: () => dashboardWidget('mailing'),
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
            canDeactivate: [unsavedChangesGuard],
            loadComponent: () =>
              import('./features/mailing/templates/template-editor.component').then(
                (m) => m.TemplateEditorComponent,
              ),
          },
          {
            path: 'new',
            data: { occurrenceContext: true },
            loadComponent: () =>
              import('./features/mailing/send/mail-send.component').then(
                (m) => m.MailSendComponent,
              ),
          },
          { path: 'contacts', redirectTo: () => dashboardWidget('people') },
          {
            path: 'campaigns/:id',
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
        data: { permissions: ADMIN_PERMISSIONS },
        loadComponent: () =>
          import('./features/admin/admin.component').then((m) => m.AdminComponent),
      },
      {
        path: 'pending-access',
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
