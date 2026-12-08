import { Component } from '@angular/core';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ConfirmDialogModule } from 'primeng/confirmdialog';
import { TabsModule } from 'primeng/tabs';
import { ToastModule } from 'primeng/toast';

import { DepartmentsCardComponent } from './components/departments-card/departments-card.component';
import { EventsCardComponent } from './components/events-card/events-card.component';
import { LegacyImportCardComponent } from './components/legacy-import-card/legacy-import-card.component';
import { OccurrencesCardComponent } from './components/occurrences-card/occurrences-card.component';
import { ProofStatesCardComponent } from './components/proof-states-card/proof-states-card.component';
import { TypesCardComponent } from './components/types-card/types-card.component';
import { UsersCardComponent } from './components/users-card/users-card.component';

@Component({
  selector: 'app-admin',
  imports: [
    ConfirmDialogModule,
    TabsModule,
    ToastModule,
    DepartmentsCardComponent,
    EventsCardComponent,
    LegacyImportCardComponent,
    OccurrencesCardComponent,
    ProofStatesCardComponent,
    TypesCardComponent,
    UsersCardComponent,
  ],
  providers: [ConfirmationService, MessageService],
  templateUrl: './admin.component.html',
})
export class AdminComponent {}
