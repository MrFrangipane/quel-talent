import { registerLocaleData } from '@angular/common';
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
import { catchError, of } from 'rxjs';

import { environment } from '../environments/environment';
import { routes } from './app.routes';
import { QuelTalentPreset } from './app.theme';
import { FRENCH_TRANSLATION } from './primeng-fr';
import {
  API_BASE_URL,
  AttendeesClient,
  AuthClient,
  DepartmentBudgetsClient,
  DepartmentsClient,
  EventsClient,
  ExpenseProofsClient,
  ExpenseReportsClient,
  ExpenseTypesClient,
  HelloAssoClient,
  IncomeProofsClient,
  IncomeTypesClient,
  ContentClient,
  InviteesClient,
  MailCampaignsClient,
  MailTemplatesClient,
  MissionTemplatesClient,
  MediaClient,
  MaintenanceClient,
  OccurrencesClient,
  PlanningClient,
  ProofStatesClient,
  PublicSurveysClient,
  PublicUnsubscribeClient,
  ReportingClient,
  SurveysClient,
  TeamsClient,
  UsersClient,
  TasksClient,
  TaskTemplatesClient,
  VolunteersClient,
} from './core/api/api-client';
import { AuthService } from './core/auth/auth.service';
import { authInterceptor } from './core/interceptors/auth.interceptor';
import { provideScrollRestoration } from './core/scroll-restoration';

registerLocaleData(localeFr);

export const appConfig: ApplicationConfig = {
  providers: [
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideRouter(
      routes,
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
    { provide: LOCALE_ID, useValue: 'fr-FR' },
    { provide: API_BASE_URL, useValue: environment.apiUrl },
    MessageService,
    ConfirmationService,
    AttendeesClient,
    AuthClient,
    DepartmentBudgetsClient,
    DepartmentsClient,
    EventsClient,
    ExpenseProofsClient,
    ExpenseReportsClient,
    ExpenseTypesClient,
    HelloAssoClient,
    IncomeProofsClient,
    IncomeTypesClient,
    ContentClient,
    InviteesClient,
    MailCampaignsClient,
    MailTemplatesClient,
    MissionTemplatesClient,
    MediaClient,
    MaintenanceClient,
    OccurrencesClient,
    PlanningClient,
    ProofStatesClient,
    PublicSurveysClient,
    PublicUnsubscribeClient,
    ReportingClient,
    SurveysClient,
    TasksClient,
    TaskTemplatesClient,
    TeamsClient,
    UsersClient,
    VolunteersClient,
    provideAppInitializer(initAuth),
  ],
};

/** Restore the session (if a token is stored) before the first navigation. */
function initAuth() {
  const authService = inject(AuthService);
  if (!authService.getToken()) return of(null);
  return authService.loadCurrentUser().pipe(
    catchError(() => {
      authService.clearSession();
      return of(null);
    }),
  );
}
