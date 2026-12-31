import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';

import {
  OrganizationClient,
  SecretState,
  ServiceAccountsRequest,
  ServiceAccountsResponse,
} from '../../../../core/api/api-client';
import { AuthService } from '../../../../core/auth/auth.service';
import { Messages } from '../../../../core/messages.service';
import { LoadState } from '../../../../core/utils/load-state';
import { LoadStateComponent } from '../../../../shared/components/load-state.component';
import { SecretFieldComponent } from './secret-field.component';

interface Form {
  treasurer_email: string;
  helloasso_organization: string;
  helloasso_client_id: string;
  /** null: unchanged */
  helloasso_client_secret: string | null;
  brevo_api_key: string | null;
  mail_from_email: string;
  mail_from_name: string;
}

function toForm(saved: ServiceAccountsResponse): Form {
  const kept = (state: SecretState) => (state === SecretState.Missing ? '' : null);
  return {
    treasurer_email: saved.treasurer_email,
    helloasso_organization: saved.helloasso_organization,
    helloasso_client_id: saved.helloasso_client_id,
    helloasso_client_secret: kept(saved.helloasso_client_secret),
    brevo_api_key: kept(saved.brevo_api_key),
    mail_from_email: saved.mail_from_email,
    mail_from_name: saved.mail_from_name,
  };
}

/** Configuration › Organisation: its own accounts on HelloAsso and Brevo, and its treasurer. */
@Component({
  selector: 'app-service-accounts-card',
  imports: [
    FormsModule,
    ButtonModule,
    CardModule,
    InputTextModule,
    MessageModule,
    LoadStateComponent,
    SecretFieldComponent,
  ],
  templateUrl: './service-accounts-card.component.html',
})
export class ServiceAccountsCardComponent implements OnInit {
  private readonly client = inject(OrganizationClient);
  private readonly messages = inject(Messages);

  /** Its accounts are refused by the backend. */
  readonly isSandbox = inject(AuthService).organization()?.is_sandbox ?? false;
  readonly state = new LoadState();
  readonly saved = signal<ServiceAccountsResponse | null>(null);
  readonly form = signal<Form | null>(null);
  readonly saving = signal(false);
  readonly dirty = computed(() => {
    const saved = this.saved();
    return !!saved && JSON.stringify(toForm(saved)) !== JSON.stringify(this.form());
  });
  readonly sendsNothing = computed(() => this.saved()?.brevo_api_key === SecretState.Missing);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.state.run(this.client.get_service_accounts(), (saved) => this.show(saved));
  }

  set(change: Partial<Form>): void {
    this.form.update((form) => form && { ...form, ...change });
  }

  save(): void {
    const form = this.form();
    if (!form || this.saving()) return;
    this.messages.clear();
    this.saving.set(true);
    const body = new ServiceAccountsRequest({
      ...form,
      helloasso_client_secret: form.helloasso_client_secret ?? undefined,
      brevo_api_key: form.brevo_api_key ?? undefined,
    });
    this.client.save_service_accounts(body).subscribe({
      next: (saved) => {
        this.saving.set(false);
        this.show(saved);
        this.messages.success('Comptes enregistrés');
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error);
      },
    });
  }

  private show(saved: ServiceAccountsResponse): void {
    this.saved.set(saved);
    this.form.set(toForm(saved));
  }
}
