import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { ConfirmDialogModule } from 'primeng/confirmdialog';
import { ToastModule } from 'primeng/toast';

import { AssociationResponse, AssociationsClient } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { LayoutService } from '../../core/layout.service';
import { MAIN_TOAST } from '../../core/messages.service';
import { LoadState } from '../../core/utils/load-state';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { AssociationsCardComponent } from './components/associations-card.component';
import { BackupExportCardComponent } from './components/backup-export-card/backup-export-card.component';
import { LegacyImportCardComponent } from './components/legacy-import-card/legacy-import-card.component';

/** What concerns the whole server. A superuser sees no data of the associations they are not in. */
@Component({
  selector: 'app-superuser',
  imports: [
    ButtonModule,
    ConfirmDialogModule,
    ToastModule,
    RouterLink,
    AssociationsCardComponent,
    BackupExportCardComponent,
    LegacyImportCardComponent,
    PageFrameComponent,
  ],
  template: `
    <p-toast [key]="mainToast" position="top-center" />
    <p-confirmdialog />
    <header class="bar">
      <p-button
        icon="pi pi-arrow-left"
        [label]="hasAssociation() && !layout.isMobile() ? 'Mon association' : ''"
        ariaLabel="Revenir à mon association"
        severity="secondary"
        [text]="true"
        routerLink="/"
      />
      <strong class="flex-grow-1">Gestion des associations</strong>
      <p-button
        [label]="layout.isMobile() ? '' : 'Déconnexion'"
        ariaLabel="Déconnexion"
        icon="pi pi-sign-out"
        severity="secondary"
        [text]="true"
        (onClick)="authService.logout()"
      />
    </header>
    <main class="p-3">
      <app-page-frame title="Gestion des associations">
        <div class="flex flex-column gap-3 md:gap-4">
          <app-associations-card
            [items]="associations()"
            [state]="state"
            (retry)="load()"
            (changed)="load()"
          />
          <app-backup-export-card />
          <app-legacy-import-card [associations]="associations()" />
        </div>
      </app-page-frame>
    </main>
  `,
  styles: `
    .bar {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      min-height: 3.75rem;
      padding: 0 1rem;
      background: var(--p-surface-0);
      box-shadow: 0 1px 3px rgb(0 0 0 / 8%);
    }
  `,
})
export class SuperuserComponent implements OnInit {
  private readonly client = inject(AssociationsClient);
  readonly authService = inject(AuthService);
  readonly layout = inject(LayoutService);
  readonly mainToast = MAIN_TOAST;

  readonly associations = signal<AssociationResponse[]>([]);
  readonly state = new LoadState();
  readonly hasAssociation = computed(() => !!this.authService.currentUser()?.associations.length);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.state.run(this.client.get_associations(), (items) => this.associations.set(items), {
      fallback: 'Impossible de charger les associations',
    });
  }
}
