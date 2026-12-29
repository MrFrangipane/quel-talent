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
  CreateOccurrenceRequest,
  EventResponse,
  OccurrenceResponse,
  OccurrencesClient,
  Permission,
  UpdateOccurrenceRequest,
} from '../../../../core/api/api-client';
import { AuthService } from '../../../../core/auth/auth.service';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { apiErrorMessage } from '../../../../core/utils/api-error';
import { fromApiDate, toApiDate } from '../../../../core/utils/dates';
import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';
import { EditDialogComponent } from '../shared/edit-dialog.component';
import { CardTexts, EditableCard } from '../shared/editable-card';
import { OccurrenceFieldsComponent, OccurrenceForm } from './occurrence-fields.component';

@Component({
  selector: 'app-occurrences-card',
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
    OccurrenceFieldsComponent,
  ],
  templateUrl: './occurrences-card.component.html',
})
export class OccurrencesCardComponent extends EditableCard<OccurrenceResponse, OccurrenceForm> {
  readonly store = inject(ReferenceDataStore);
  readonly authService = inject(AuthService);
  readonly Permission = Permission;
  private readonly client = inject(OccurrencesClient);
  private readonly confirmationService = inject(ConfirmationService);

  readonly event = signal<EventResponse | null>(null);

  readonly dialogHeader = computed(() =>
    this.editing() ? "Modifier l'occurrence" : 'Nouvelle occurrence',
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
      loadFailed: 'Impossible de charger les occurrences',
      created: 'Occurrence créée',
      updated: 'Occurrence mise à jour',
      saveFailed: "Impossible d'enregistrer l'occurrence",
    };
  }

  protected emptyForm(): OccurrenceForm {
    return { name: '', date: null, attendanceLimit: 0, ticketPrice: 0, margin: 10 };
  }

  protected toForm(item: OccurrenceResponse): OccurrenceForm {
    return {
      name: item.name,
      date: fromApiDate(item.date),
      attendanceLimit: item.attendance_limit,
      ticketPrice: item.ticket_price,
      margin: item.budget_security_margin_percent,
    };
  }

  protected fetch(): Observable<OccurrenceResponse[]> {
    return this.client.get_occurrences(this.event()!.id, true);
  }

  protected send(
    form: OccurrenceForm,
    editing: OccurrenceResponse | null,
  ): Observable<OccurrenceResponse> {
    return editing
      ? this.client.update_occurrence(
          editing.id,
          new UpdateOccurrenceRequest({
            name: form.name.trim(),
            date: toApiDate(form.date!),
            helloasso_slugs: editing.helloasso_slugs,
            attendance_limit: form.attendanceLimit,
            ticket_price: form.ticketPrice,
            budget_security_margin_percent: form.margin,
          }),
        )
      : this.client.create_occurrence(
          this.event()!.id,
          new CreateOccurrenceRequest({ name: form.name.trim(), date: toApiDate(form.date!) }),
        );
  }

  protected override onSaved(occurrence: OccurrenceResponse): void {
    this.store.upsertOccurrence(occurrence);
  }

  confirmDelete(item: OccurrenceResponse): void {
    this.confirmationService.confirm({
      header: "Supprimer l'occurrence",
      message: `Marquer ${item.name} comme supprimée ? Elle pourra être restaurée.`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () => this.run(this.client.mark_occurrence_deleted(item.id), 'Occurrence supprimée'),
    });
  }

  restore(item: OccurrenceResponse): void {
    this.run(this.client.restore_occurrence(item.id), 'Occurrence restaurée');
  }

  private run(request: Observable<OccurrenceResponse>, success: string): void {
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
