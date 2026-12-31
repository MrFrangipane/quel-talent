import { APP_BASE_HREF, registerLocaleData } from '@angular/common';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import localeFr from '@angular/common/locales/fr';
import {
  ApplicationConfig,
  inject,
  LOCALE_ID,
  provideAppInitializer,
  provideZoneChangeDetection,
} from '@angular/core';
import { provideRouter, withComponentInputBinding, withInMemoryScrolling } from '@angular/router';
import { ConfirmationService, MessageService } from 'primeng/api';
import { providePrimeNG } from 'primeng/config';
import { catchError, of, tap } from 'rxjs';

import { environment } from '../environments/environment';
import { organizationRoutes, globalRoutes } from './app.routes';
import { QuelTalentPreset } from './app.theme';
import { FRENCH_TRANSLATION } from './primeng-fr';
import {
  API_BASE_URL,
  SandboxesClient,
  OrganizationClient,
  OrganizationsClient,
  AttendeesClient,
  AuthClient,
  DepartmentBudgetsClient,
  DepartmentsClient,
  EventsClient,
  EventTemplatesClient,
  ExpenseProofsClient,
  ExpenseReportsClient,
  ExpenseTypesClient,
  TicketingClient,
  IncomeProofsClient,
  IncomeTypesClient,
  JoinClient,
  ContentClient,
  InviteesClient,
  MailCampaignsClient,
  MailTemplatesClient,
  MediaClient,
  MaintenanceClient,
  MoodboardClient,
  EditionsClient,
  PlanningClient,
  ProofStatesClient,
  PublicSurveysClient,
  PublicUnsubscribeClient,
  ReportingClient,
  SurveysClient,
  TeamsClient,
  UsersClient,
  TasksClient,
  VolunteersClient,
} from './core/api/api-client';
import {
  ORGANIZATION_SLUG,
  lastOrganization,
  ROUTER_BASE,
} from './core/organization/organization-path';
import { BrandingService } from './core/organization/branding.service';
import { AuthService } from './core/auth/auth.service';
import { authInterceptor } from './core/interceptors/auth.interceptor';
import { provideScrollRestoration } from './core/scroll-restoration';
import { LOCALE } from './core/utils/locale';

registerLocaleData(localeFr);

export const appConfig: ApplicationConfig = {
  providers: [
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideRouter(
      ORGANIZATION_SLUG ? organizationRoutes : globalRoutes,
      withComponentInputBinding(),
      // Records the scroll positions; provideScrollRestoration() decides where to scroll.
      withInMemoryScrolling({ scrollPositionRestoration: 'disabled' }),
    ),
    provideScrollRestoration(),
    provideHttpClient(withInterceptors([authInterceptor])),
    providePrimeNG({
      theme: { preset: QuelTalentPreset, options: { darkModeSelector: '.app-dark' } },
      translation: FRENCH_TRANSLATION,
    }),
    // Every route and link is relative to the organization of the address. Assets are not: they
    // follow <base href="/"> of index.html.
    { provide: APP_BASE_HREF, useValue: ROUTER_BASE },
    { provide: LOCALE_ID, useValue: LOCALE },
    { provide: API_BASE_URL, useValue: environment.apiUrl },
    MessageService,
    ConfirmationService,
    OrganizationClient,
    OrganizationsClient,
    SandboxesClient,
    AttendeesClient,
    AuthClient,
    DepartmentBudgetsClient,
    DepartmentsClient,
    EventsClient,
    EventTemplatesClient,
    ExpenseProofsClient,
    ExpenseReportsClient,
    ExpenseTypesClient,
    TicketingClient,
    IncomeProofsClient,
    IncomeTypesClient,
    JoinClient,
    ContentClient,
    InviteesClient,
    MailCampaignsClient,
    MailTemplatesClient,
    MediaClient,
    MaintenanceClient,
    MoodboardClient,
    EditionsClient,
    PlanningClient,
    ProofStatesClient,
    PublicSurveysClient,
    PublicUnsubscribeClient,
    ReportingClient,
    SurveysClient,
    TasksClient,
    TeamsClient,
    UsersClient,
    VolunteersClient,
    provideAppInitializer(initAuth),
  ],
};

/** Restore the session (if a token is stored) before the first navigation. */
function initAuth() {
  const authService = inject(AuthService);
  const branding = inject(BrandingService);
  if (!authService.getToken()) return of(null);
  return authService.loadCurrentUser().pipe(
    tap(() => {
      const organization = authService.organization();
      if (!organization) return;
      branding.apply(organization);
      lastOrganization.write(organization.slug);
    }),
    catchError(() => {
      authService.clearSession();
      return of(null);
    }),
  );
}
