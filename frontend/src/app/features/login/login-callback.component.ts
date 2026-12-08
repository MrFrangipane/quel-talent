import { Component, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { MessageModule } from 'primeng/message';
import { ProgressSpinnerModule } from 'primeng/progressspinner';

import { AuthService } from '../../core/auth/auth.service';
import { apiErrorMessage } from '../../core/utils/api-error';

/** Where the identity provider sends the browser back after "Continuer avec Google". */
@Component({
  selector: 'app-login-callback',
  imports: [ButtonModule, CardModule, MessageModule, ProgressSpinnerModule, RouterLink],
  template: `
    <div class="flex align-items-center justify-content-center min-h-screen p-3">
      <p-card [style]="{ width: '24rem' }">
        @if (errorMessage()) {
          <div class="flex flex-column gap-4">
            <p-message severity="error" [text]="errorMessage()" />
            <p-button
              label="Retour à la connexion"
              icon="pi pi-arrow-left"
              routerLink="/login"
              [fluid]="true"
            />
          </div>
        } @else {
          <div class="flex flex-column align-items-center gap-3">
            <p-progress-spinner strokeWidth="4" [style]="{ width: '3rem', height: '3rem' }" />
            <span class="text-color-secondary">Connexion en cours…</span>
          </div>
        }
      </p-card>
    </div>
  `,
})
export class LoginCallbackComponent implements OnInit {
  private readonly authService = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly errorMessage = signal('');

  ngOnInit(): void {
    const params = this.route.snapshot.queryParamMap;
    const code = params.get('code');
    const state = params.get('state') ?? '';
    const error = params.get('error');

    if (error || !code) {
      this.errorMessage.set(
        error === 'access_denied'
          ? 'Connexion Google annulée'
          : (params.get('error_description') ?? 'Connexion Google impossible'),
      );
      return;
    }

    this.authService.completeGoogleLogin(code, state).subscribe({
      next: () =>
        this.router.navigateByUrl(this.authService.getDefaultRoute(), { replaceUrl: true }),
      error: (err) => {
        this.authService.clearSession();
        this.errorMessage.set(
          err instanceof Error ? err.message : apiErrorMessage(err, 'Connexion Google refusée'),
        );
      },
    });
  }
}
