import { Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ConfirmDialogModule } from 'primeng/confirmdialog';
import { TabsModule } from 'primeng/tabs';
import { ToastModule } from 'primeng/toast';

import { Permission } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { ADMIN_TABS } from './admin-tabs';
import { EventsCardComponent } from './components/events-card/events-card.component';
import { BackupExportCardComponent } from './components/backup-export-card/backup-export-card.component';
import { IconItemsCardComponent } from './components/icon-items-card/icon-items-card.component';
import { LegacyImportCardComponent } from './components/legacy-import-card/legacy-import-card.component';
import { OccurrencesCardComponent } from './components/occurrences-card/occurrences-card.component';
import { ProofStatesCardComponent } from './components/proof-states-card/proof-states-card.component';
import { UsersCardComponent } from './components/users-card/users-card.component';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { SuppressionsCardComponent } from '../mailing/contacts/suppressions-card.component';
import { MailStyleCardComponent } from '../mailing/templates/mail-style-card.component';
import { MissionTemplatesCardComponent } from '../planning/templates/mission-templates-card.component';
import { TaskTemplatesCardComponent } from '../tasks/templates/task-templates-card.component';
import { TemplatesCardComponent } from '../mailing/templates/templates-card.component';

@Component({
  selector: 'app-admin',
  imports: [
    ConfirmDialogModule,
    TabsModule,
    ToastModule,
    EventsCardComponent,
    BackupExportCardComponent,
    IconItemsCardComponent,
    LegacyImportCardComponent,
    MailStyleCardComponent,
    OccurrencesCardComponent,
    ProofStatesCardComponent,
    UsersCardComponent,
    PageFrameComponent,
    SuppressionsCardComponent,
    MissionTemplatesCardComponent,
    TaskTemplatesCardComponent,
    TemplatesCardComponent,
  ],
  providers: [ConfirmationService, MessageService],
  templateUrl: './admin.component.html',
  // Phones: the tab panel, card and table paddings stack up and leave little room for the
  // content, so the panel loses its side padding and cards, titles and cells tighten up.
  styles: `
    @media (max-width: 767.98px) {
      :host ::ng-deep {
        .p-tabpanels {
          padding: 1rem 0 0;
        }
        .p-card-body {
          padding: 1rem;
          gap: 0.75rem;
        }
        .p-card-title {
          font-size: 1.125rem;
        }
        .p-datatable-thead > tr > th,
        .p-datatable-tbody > tr > td {
          padding: 0.5rem;
        }
        .p-message-text {
          font-size: 0.875rem;
        }
      }
    }
  `,
})
export class AdminComponent {
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  readonly authService = inject(AuthService);
  readonly Permission = Permission;

  /** Those the user has access to, and only their cards: the API would refuse the others' data. */
  readonly tabs = computed(() => ADMIN_TABS.filter((tab) => this.authService.can(tab.permission)));
  private readonly firstTab = computed(() => this.tabs()[0]?.value ?? '');

  /** Bumped after a legacy import, to reload every card. */
  readonly dataVersion = signal(0);

  /** In the URL (?tab=…): a reload, a shared link or back from another page reopens it. */
  readonly tab = signal(this.requestedTab());

  shows(tab: string): boolean {
    return this.tabs().some((item) => item.value === tab);
  }

  private requestedTab(): string {
    const tab = this.route.snapshot.queryParamMap.get('tab');
    return tab && this.shows(tab) ? tab : this.firstTab();
  }

  setTab(tab: string | number | undefined): void {
    this.tab.set(String(tab ?? this.firstTab()));
    // Replaces the entry: switching tabs is not a page of its own, back leaves the admin page.
    this.router.navigate([], {
      queryParams: { tab: this.tab() === this.firstTab() ? null : this.tab() },
      replaceUrl: true,
    });
  }
}
