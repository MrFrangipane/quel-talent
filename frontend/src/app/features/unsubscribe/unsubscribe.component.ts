import { Component, inject, input, OnInit, signal } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { MessageModule } from 'primeng/message';

import { PublicUnsubscribeClient, UnsubscribeResponse } from '../../core/api/api-client';
import { BrandingService } from '../../core/organization/branding.service';
import { apiErrorMessage } from '../../core/utils/api-error';
import { LoadState } from '../../core/utils/load-state';
import { LoadStateComponent } from '../../shared/components/load-state.component';
import { PublicBrandComponent } from '../../shared/components/public-brand.component';

/** The page an email's "Ne plus recevoir ces emails" link opens: no account, one button. */
@Component({
  selector: 'app-unsubscribe',
  imports: [ButtonModule, CardModule, LoadStateComponent, MessageModule, PublicBrandComponent],
  template: `
    <div class="unsubscribe-page">
      <p-card [style]="{ width: '100%', maxWidth: '32rem' }">
        <div class="flex flex-column align-items-center gap-3 text-center">
          @if (state()) {
            <app-public-brand />
          }

          <app-load-state
            class="flex flex-column align-items-center gap-3 w-full"
            [state]="loadState"
            shape="text"
            (retry)="load()"
          >
            <ng-template>
              @if (error()) {
                <p-message severity="error" [text]="error()!" styleClass="w-full" />
              }
              @if (state(); as state) {
                @if (state.unsubscribed) {
                  <p-message severity="success" styleClass="w-full">
                    C'est fait : {{ state.email_masked }} ne recevra plus les emails de «
                    {{ state.organization.name }} ».
                  </p-message>
                } @else {
                  <p class="m-0">
                    Ne plus recevoir les emails de « {{ state.organization.name }} » à
                    <strong>{{ state.email_masked }}</strong> ?
                  </p>
                  <p-button
                    label="Me désinscrire"
                    icon="pi pi-ban"
                    [loading]="saving()"
                    (onClick)="confirm()"
                  />
                }
              }
            </ng-template>
          </app-load-state>
        </div>
      </p-card>
    </div>
  `,
  styles: `
    .unsubscribe-page {
      display: flex;
      justify-content: center;
      align-items: flex-start;
      padding: 2rem 1rem;
      min-height: 100vh;
      box-sizing: border-box;
    }
  `,
})
export class UnsubscribeComponent implements OnInit {
  private readonly branding = inject(BrandingService);
  private readonly client = inject(PublicUnsubscribeClient);

  /** Route parameter (component input binding). */
  readonly token = input.required<string>();

  readonly state = signal<UnsubscribeResponse | null>(null);
  readonly loadState = new LoadState();
  readonly saving = signal(false);
  /** Of the button. */
  readonly error = signal<string | null>(null);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loadState.run(this.client.get_unsubscribe(this.token()), (state) => {
      this.branding.apply(state.organization);
      this.state.set(state);
    });
  }

  confirm(): void {
    this.saving.set(true);
    this.error.set(null);
    this.client.unsubscribe(this.token()).subscribe({
      next: (state) => {
        this.saving.set(false);
        this.state.set(state);
      },
      error: (error) => {
        this.saving.set(false);
        this.error.set(apiErrorMessage(error));
      },
    });
  }
}
