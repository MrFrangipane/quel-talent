import { inject } from '@angular/core';
import { Router, UrlTree } from '@angular/router';
import { Routes } from '@angular/router';

function dashboardWidget(widget: string): UrlTree {
  return inject(Router).createUrlTree(['/event-dashboard'], {
    queryParams: { dashboard_widget: widget },
  });
}

import { Role } from './core/api/api-client';
import { adminGuard, roleGuard } from './core/guards/role.guard';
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
        path: 'my-expenses',
        canActivate: [roleGuard],
        data: { roles: [Role.Staff] },
        loadComponent: () =>
          import('./features/my-expenses/my-expenses.component').then((m) => m.MyExpensesComponent),
      },
      {
        path: 'submit-expense',
        canActivate: [roleGuard],
        data: { roles: [Role.Staff], occurrenceContext: true },
        loadComponent: () =>
          import('./features/submit-expense/submit-expense.component').then(
            (m) => m.SubmitExpenseComponent,
          ),
      },
      {
        path: 'submit-income',
        canActivate: [roleGuard],
        data: { roles: [Role.Accountant], occurrenceContext: true },
        loadComponent: () =>
          import('./features/submit-income/submit-income.component').then(
            (m) => m.SubmitIncomeComponent,
          ),
      },
      {
        path: 'statistics',
        canActivate: [roleGuard],
        data: { roles: [Role.Staff, Role.Accountant] },
        loadComponent: () =>
          import('./features/statistics/statistics.component').then((m) => m.StatisticsComponent),
      },
      {
        path: 'review-expenses',
        canActivate: [roleGuard],
        data: { roles: [Role.Accountant], occurrenceContext: true },
        loadComponent: () =>
          import('./features/review-expenses/review-expenses.component').then(
            (m) => m.ReviewExpensesComponent,
          ),
      },
      {
        path: 'event-dashboard',
        canActivate: [roleGuard],
        data: { roles: [Role.Staff, Role.Accountant], occurrenceContext: true },
        loadComponent: () =>
          import('./features/event-dashboard/event-dashboard.component').then(
            (m) => m.EventDashboardComponent,
          ),
      },
      {
        path: 'mailing',
        canActivate: [adminGuard],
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
          { path: 'contacts', redirectTo: () => dashboardWidget('invitees') },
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
        canActivate: [adminGuard],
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
