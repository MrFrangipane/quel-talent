import { Component, computed, inject, input, OnInit, signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { MessageModule } from 'primeng/message';

import { JoinClient, PublicOrganizationResponse } from '../../core/api/api-client';
import { organizationPath, leaveTo } from '../../core/organization/organization-path';
import { BrandingService } from '../../core/organization/branding.service';
import { AuthService } from '../../core/auth/auth.service';
import { apiErrorMessage } from '../../core/utils/api-error';
import { LoadState } from '../../core/utils/load-state';
import { LoadStateComponent } from '../../shared/components/load-state.component';
import { PublicBrandComponent } from '../../shared/components/public-brand.component';
import { SandboxBannerComponent } from '../../shared/components/sandbox-banner.component';

/** In the address once back from the login page: they already asked to join. */
const JOIN_NOW = 'now';

/** The link the admins of an organization share: whoever opens it and logs in becomes a member. */
@Component({
  selector: 'app-join',
  imports: [
    ButtonModule,
    CardModule,
    LoadStateComponent,
    MessageModule,
    PublicBrandComponent,
    SandboxBannerComponent,
  ],
  template: `
    @if (organization()?.is_sandbox) {
      <app-sandbox-banner />
    }
    <div class="flex align-items-center justify-content-center min-h-screen p-3">
      <p-card [style]="{ width: '28rem', maxWidth: '100%' }">
        <app-load-state
          class="flex flex-column gap-3 text-center"
          [state]="state"
          shape="text"
          (retry)="load()"
        >
          <ng-template>
            <app-public-brand />
            @if (error()) {
              <p-message severity="error" [text]="error()!" />
            }
            @if (user(); as user) {
              <p class="m-0">
                Rejoindre « {{ organization()?.name }} » avec le compte
                <strong>{{ user.email }}</strong> ?
              </p>
              <p-button
                label="Rejoindre l'organisation"
                icon="pi pi-user-plus"
                [fluid]="true"
                [loading]="joining()"
                (onClick)="join()"
              />
              <p-button
                label="Utiliser un autre compte"
                severity="secondary"
                [text]="true"
                [disabled]="joining()"
                (onClick)="logIn()"
              />
            } @else {
              <p class="m-0">
                Vous êtes invité à rejoindre « {{ organization()?.name }} ». Connectez-vous pour
                continuer.
              </p>
              <p-button
                label="Se connecter"
                icon="pi pi-sign-in"
                [fluid]="true"
                (onClick)="logIn()"
              />
            }
          </ng-template>
        </app-load-state>
      </p-card>
    </div>
  `,
})
export class JoinComponent implements OnInit {
  private readonly client = inject(JoinClient);
  private readonly authService = inject(AuthService);
  private readonly branding = inject(BrandingService);
  private readonly joinNow = inject(ActivatedRoute).snapshot.queryParamMap.has(JOIN_NOW);

  /** Route parameter (component input binding). */
  readonly secret = input.required<string>();

  readonly state = new LoadState();
  readonly organization = signal<PublicOrganizationResponse | null>(null);
  readonly joining = signal(false);
  /** Of the button. */
  readonly error = signal<string | null>(null);
  readonly user = computed(() =>
    this.authService.isAuthenticated() ? this.authService.currentUser() : null,
  );

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.state.run(this.client.get_join_preview(this.secret()), (organization) => {
      this.branding.apply(organization);
      this.organization.set(organization);
      if (this.joinNow && this.user()) this.join();
    });
  }

  logIn(): void {
    this.authService.askLogin(`/join/${encodeURIComponent(this.secret())}?${JOIN_NOW}`);
  }

  join(): void {
    this.joining.set(true);
    this.error.set(null);
    this.client.join_organization(this.secret()).subscribe({
      next: ({ slug }) => leaveTo(organizationPath(slug), { replace: true }),
      error: (error) => {
        this.joining.set(false);
        this.error.set(apiErrorMessage(error));
      },
    });
  }
}
