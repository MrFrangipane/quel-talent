import { Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';

import { AuthService } from '../../core/auth/auth.service';
import { Messages } from '../../core/messages.service';
import { PageFrameComponent } from '../../shared/components/page-frame.component';

@Component({
  selector: 'app-pending-access',
  imports: [ButtonModule, CardModule, PageFrameComponent],
  template: `
    <app-page-frame title="Accès en attente">
      <p-card [style]="{ maxWidth: '32rem' }">
        <p class="mt-0">
          Vous avez bien rejoint « {{ authService.organization()?.name }} », mais aucun accès ne
          vous a encore été attribué.
        </p>
        <p>Un administrateur de l'organisation doit vous donner un rôle (membre, organisateur…).</p>
        <p-button
          label="Réessayer"
          icon="pi pi-refresh"
          [loading]="loading()"
          (onClick)="retry()"
        />
      </p-card>
    </app-page-frame>
  `,
})
export class PendingAccessComponent {
  readonly authService = inject(AuthService);

  private readonly router = inject(Router);
  private readonly messages = inject(Messages);

  readonly loading = signal(false);

  retry(): void {
    this.loading.set(true);
    this.messages.clear();
    this.authService.loadCurrentUser().subscribe({
      next: () => {
        this.loading.set(false);
        this.router.navigateByUrl(this.authService.getDefaultRoute());
      },
      error: (error) => {
        this.loading.set(false);
        this.messages.error(error);
      },
    });
  }
}
