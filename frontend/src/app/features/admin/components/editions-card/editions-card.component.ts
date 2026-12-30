import { CurrencyPipe, DatePipe } from '@angular/common';
import { Component, computed, effect, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { Observable } from 'rxjs';

import {
  CreateEditionRequest,
  EventResponse,
  EditionResponse,
  EditionsClient,
  Permission,
  UpdateEditionRequest,
} from '../../../../core/api/api-client';
import { AuthService } from '../../../../core/auth/auth.service';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { apiErrorMessage } from '../../../../core/utils/api-error';
import { fromApiDate, toApiDate } from '../../../../core/utils/dates';
import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';
import { EditDialogComponent } from '../shared/edit-dialog.component';
import { CardTexts, EditableCard } from '../shared/editable-card';
import { EditionFieldsComponent, EditionForm } from './edition-fields.component';

@Component({
  selector: 'app-editions-card',
  imports: [
    NoTouchAutofocusDirective,
    CurrencyPipe,
    DatePipe,
    FormsModule,
    ButtonModule,
    CardModule,
    SelectModule,
    TableModule,
    TagModule,
    EditDialogComponent,
    EditionFieldsComponent,
  ],
  templateUrl: './editions-card.component.html',
})
export class EditionsCardComponent extends EditableCard<EditionResponse, EditionForm> {
  readonly store = inject(ReferenceDataStore);
  readonly authService = inject(AuthService);
  readonly Permission = Permission;
  private readonly client = inject(EditionsClient);
  private readonly confirmationService = inject(ConfirmationService);

  readonly event = signal<EventResponse | null>(null);

  readonly dialogHeader = computed(() =>
    this.editing() ? "Modifier l'édition" : 'Nouvelle édition',
  );

  constructor() {
    super();
    this.store.load();
    effect(() => {
      if (this.event()) this.load();
      else this.items.set([]);
    });
  }

  /** Nothing to load before an event is picked. */
  override ngOnInit(): void {}

  protected texts(): CardTexts {
    return {
      loadFailed: 'Impossible de charger les éditions',
      created: 'Édition créée',
      updated: 'Édition mise à jour',
      saveFailed: "Impossible d'enregistrer l'édition",
    };
  }

  protected emptyForm(): EditionForm {
    return { name: '', date: null, attendanceLimit: 0, ticketPrice: 0, margin: 10 };
  }

  protected toForm(item: EditionResponse): EditionForm {
    return {
      name: item.name,
      date: fromApiDate(item.date),
      attendanceLimit: item.attendance_limit,
      ticketPrice: item.ticket_price,
      margin: item.budget_security_margin_percent,
    };
  }

  protected fetch(): Observable<EditionResponse[]> {
    return this.client.get_editions(this.event()!.id, true);
  }

  protected send(form: EditionForm, editing: EditionResponse | null): Observable<EditionResponse> {
    return editing
      ? this.client.update_edition(
          editing.id,
          new UpdateEditionRequest({
            name: form.name.trim(),
            date: toApiDate(form.date!),
            helloasso_slugs: editing.helloasso_slugs,
            attendance_limit: form.attendanceLimit,
            ticket_price: form.ticketPrice,
            budget_security_margin_percent: form.margin,
          }),
        )
      : this.client.create_edition(
          this.event()!.id,
          new CreateEditionRequest({ name: form.name.trim(), date: toApiDate(form.date!) }),
        );
  }

  protected override onSaved(edition: EditionResponse): void {
    this.store.upsertEdition(edition);
  }

  confirmDelete(item: EditionResponse): void {
    this.confirmationService.confirm({
      header: "Supprimer l'édition",
      message: `Marquer ${item.name} comme supprimée ? Elle pourra être restaurée.`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () => this.run(this.client.mark_edition_deleted(item.id), 'Édition supprimée'),
    });
  }

  restore(item: EditionResponse): void {
    this.run(this.client.restore_edition(item.id), 'Édition restaurée');
  }

  private run(request: Observable<EditionResponse>, success: string): void {
    request.subscribe({
      next: () => {
        this.toast('success', success);
        this.load();
        this.store.refresh().subscribe();
      },
      error: (error) => this.toast('error', apiErrorMessage(error)),
    });
  }
}
