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
  templateUrl: './login.component.html',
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
