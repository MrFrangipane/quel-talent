import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { InputTextModule } from 'primeng/inputtext';

import { OrganizationClient } from '../../../core/api/api-client';
import { joinUrl } from '../../../core/organization/join-link';
import { AuthService } from '../../../core/auth/auth.service';
import { Messages } from '../../../core/messages.service';
import { askConfirmation } from '../../../core/utils/confirm';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';

/** Configuration › Utilisateurs: how new people come in. */
@Component({
  selector: 'app-join-link-card',
  imports: [ButtonModule, CardModule, InputTextModule, LoadStateComponent],
  template: `
    <p-card header="Inviter des membres">
      <app-load-state [state]="state" shape="text" (retry)="load()">
        <ng-template>
          <p class="mt-0">
            Envoyez ce lien aux personnes de votre organisation. Une fois connectées, elles
            apparaissent ci-dessous{{
              isSandbox ? '.' : ' et attendent que vous leur donniez un rôle.'
            }}
          </p>
          <div class="flex flex-wrap gap-2">
            <input
              pInputText
              readonly
              class="flex-grow-1"
              style="min-width: 16rem"
              aria-label="Lien pour rejoindre l'organisation"
              [value]="url()"
              (focus)="select($event)"
            />
            <p-button
              label="Copier le lien"
              icon="pi pi-copy"
              (onClick)="messages.copy(url(), 'Lien copié')"
            />
            <p-button
              label="Remplacer le lien"
              icon="pi pi-refresh"
              severity="secondary"
              [text]="true"
              [loading]="replacing()"
              (onClick)="confirmReplace()"
            />
          </div>
        </ng-template>
      </app-load-state>
    </p-card>
  `,
})
export class JoinLinkCardComponent implements OnInit {
  readonly isSandbox = inject(AuthService).organization()?.is_sandbox ?? false;
  private readonly client = inject(OrganizationClient);
  private readonly confirmationService = inject(ConfirmationService);
  readonly messages = inject(Messages);

  readonly state = new LoadState();
  private readonly secret = signal('');
  readonly url = computed(() => joinUrl(this.secret()));
  readonly replacing = signal(false);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.state.run(this.client.get_join_link(), ({ secret }) => this.secret.set(secret));
  }

  select(event: FocusEvent): void {
    (event.target as HTMLInputElement).select();
  }

  confirmReplace(): void {
    askConfirmation(this.confirmationService, {
      header: 'Remplacer le lien ?',
      message:
        "L'ancien lien ne fonctionnera plus : vous devrez envoyer le nouveau à ceux qui ne l'ont " +
        'pas encore ouvert. Les membres actuels gardent leur accès.',
      acceptLabel: 'Remplacer',
      danger: true,
      accept: () => this.replace(),
    });
  }

  private replace(): void {
    this.messages.clear();
    this.replacing.set(true);
    this.client.replace_join_link().subscribe({
      next: ({ secret }) => {
        this.replacing.set(false);
        this.secret.set(secret);
      },
      error: (error) => {
        this.replacing.set(false);
        this.messages.error(error);
      },
    });
  }
}
