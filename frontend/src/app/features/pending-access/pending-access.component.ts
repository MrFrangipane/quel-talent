import { Component, inject } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';

import { AuthService } from '../../core/auth/auth.service';
import { PageFrameComponent } from '../../shared/components/page-frame.component';

@Component({
  selector: 'app-pending-access',
  imports: [ButtonModule, CardModule, PageFrameComponent],
  template: `
    <app-page-frame title="Accès en attente">
      <p-card [style]="{ maxWidth: '32rem' }">
        <p class="mt-0">
          Votre compte est bien créé, mais aucun accès ne vous a encore été attribué.
        </p>
        <p>Un administrateur doit vous donner un rôle (membre, organisateur…).</p>
        <p-button label="Réessayer" icon="pi pi-refresh" (onClick)="retry()" />
      </p-card>
    </app-page-frame>
  `,
})
export class PendingAccessComponent {
  private readonly authService = inject(AuthService);

  retry(): void {
    this.authService.loadCurrentUser().subscribe(() => {
      window.location.assign(this.authService.getDefaultRoute());
    });
  }
}
