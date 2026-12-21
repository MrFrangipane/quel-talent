import { Component, signal } from '@angular/core';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ConfirmDialogModule } from 'primeng/confirmdialog';
import { TabsModule } from 'primeng/tabs';
import { ToastModule } from 'primeng/toast';

import { DepartmentsCardComponent } from './components/departments-card/departments-card.component';
import { EventsCardComponent } from './components/events-card/events-card.component';
import { BackupExportCardComponent } from './components/backup-export-card/backup-export-card.component';
import { LegacyImportCardComponent } from './components/legacy-import-card/legacy-import-card.component';
import { OccurrencesCardComponent } from './components/occurrences-card/occurrences-card.component';
import { ProofStatesCardComponent } from './components/proof-states-card/proof-states-card.component';
import { TypesCardComponent } from './components/types-card/types-card.component';
import { UsersCardComponent } from './components/users-card/users-card.component';
import { PageFrameComponent } from '../../shared/components/page-frame.component';

@Component({
  selector: 'app-admin',
  imports: [
    ConfirmDialogModule,
    TabsModule,
    ToastModule,
    DepartmentsCardComponent,
    EventsCardComponent,
    BackupExportCardComponent,
    LegacyImportCardComponent,
    OccurrencesCardComponent,
    ProofStatesCardComponent,
    TypesCardComponent,
    UsersCardComponent,
    PageFrameComponent,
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
  /** Bumped after a legacy import, to reload every card. */
  readonly dataVersion = signal(0);
}
