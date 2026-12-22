import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { DividerModule } from 'primeng/divider';
import { FloatLabelModule } from 'primeng/floatlabel';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { PasswordModule } from 'primeng/password';

import { environment } from '../../../environments/environment';
import { AuthService } from '../../core/auth/auth.service';
import { apiErrorMessage } from '../../core/utils/api-error';

@Component({
  selector: 'app-login',
  imports: [
    ReactiveFormsModule,
    ButtonModule,
    CardModule,
    DividerModule,
    FloatLabelModule,
    InputTextModule,
    MessageModule,
    PasswordModule,
  ],
  template: `
    <div class="flex align-items-center justify-content-center min-h-screen p-3">
      <p-card [style]="{ width: '24rem' }">
        <div class="text-center mb-4">
          <img src="logo.png" alt="" style="height: 6rem" />
          <h1 class="text-primary text-2xl font-bold mb-0">Quel Talent !</h1>
        </div>
        <form class="flex flex-column gap-4" [formGroup]="form" (ngSubmit)="submit()">
          <div>
            <p-floatlabel variant="on">
              <input
                pInputText
                id="email"
                type="email"
                autocomplete="username"
                class="w-full"
                formControlName="email"
              />
              <label for="email">Email</label>
            </p-floatlabel>
            @if (form.controls.email.touched && form.controls.email.invalid) {
              <small class="text-red-500">Email valide requis</small>
            }
          </div>
          <div>
            <p-floatlabel variant="on">
              <p-password
                inputId="password"
                formControlName="password"
                [feedback]="false"
                [toggleMask]="true"
                [fluid]="true"
                autocomplete="current-password"
              />
              <label for="password">Mot de passe</label>
            </p-floatlabel>
            @if (form.controls.password.touched && form.controls.password.invalid) {
              <small class="text-red-500">Mot de passe requis</small>
            }
          </div>
          @if (errorMessage()) {
            <p-message severity="error" [text]="errorMessage()" />
          }
          <p-button
            type="submit"
            label="Connexion"
            icon="pi pi-sign-in"
            [loading]="loading()"
            [fluid]="true"
          />
          <p-divider align="center" styleClass="my-0"
            ><small class="text-color-secondary">ou</small></p-divider
          >
          <p-button
            type="button"
            label="Continuer avec Google"
            icon="pi pi-google"
            severity="secondary"
            [outlined]="true"
            [loading]="googleLoading()"
            [fluid]="true"
            (onClick)="loginWithGoogle()"
          />
          @if (!isProduction) {
            <small class="text-color-secondary text-center">
              Développement : admin&#64;quel-talent.local / quel-talent
            </small>
          }
        </form>
      </p-card>
    </div>
  `,
})
export class LoginComponent {
  private readonly authService = inject(AuthService);
  private readonly router = inject(Router);
  private readonly formBuilder = inject(FormBuilder);

  readonly isProduction = environment.production;
  readonly loading = signal(false);
  readonly googleLoading = signal(false);
  readonly errorMessage = signal('');
  readonly form = this.formBuilder.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', Validators.required],
  });

  loginWithGoogle(): void {
    this.googleLoading.set(true);
    this.errorMessage.set('');
    this.authService.startGoogleLogin().subscribe({
      // On success the browser is already leaving the app: keep the spinner.
      error: (error) => {
        this.googleLoading.set(false);
        this.errorMessage.set(apiErrorMessage(error, 'Connexion Google indisponible'));
      },
    });
  }

  submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const { email, password } = this.form.getRawValue();
    this.loading.set(true);
    this.errorMessage.set('');
    this.authService.login(email.trim(), password).subscribe({
      next: () => {
        this.loading.set(false);
        // Replaces the login page: back must not land on it once signed in.
        this.router.navigateByUrl(this.authService.getDefaultRoute(), { replaceUrl: true });
      },
      error: (error) => {
        this.loading.set(false);
        this.authService.clearSession();
        this.errorMessage.set(apiErrorMessage(error, 'Identifiants invalides'));
      },
    });
  }
}
