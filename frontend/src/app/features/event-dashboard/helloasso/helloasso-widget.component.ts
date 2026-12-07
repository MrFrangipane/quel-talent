import { Component, effect, inject, input, OnInit, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { FieldsetModule } from 'primeng/fieldset';
import { MultiSelectModule } from 'primeng/multiselect';

import {
  HelloAssoClient,
  OccurrenceHelloAssoRequest,
  OccurrenceResponse,
  OccurrencesClient,
  TicketedEventResponse,
} from '../../../core/api/api-client';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';

@Component({
  selector: 'app-helloasso-widget',
  imports: [FormsModule, ButtonModule, FieldsetModule, MultiSelectModule],
  template: `
    <p-fieldset legend="Associer à des évènements Hello Asso">
      <div class="flex flex-column gap-3 mx-auto" style="max-width: 28rem">
        @for (event of selected; track event.slug) {
          <a [href]="event.url" target="_blank" rel="noopener">
            @if (event.banner_url) {
              <img [src]="event.banner_url" [alt]="event.title" class="w-full" />
            } @else {
              {{ event.title }}
            }
          </a>
        }
        <p-multiselect
          [options]="events()"
          [(ngModel)]="selected"
          optionLabel="title"
          placeholder="Sélectionner un ou plusieurs évènements"
          appendTo="body"
          styleClass="w-full"
        />
        <div class="flex justify-content-center">
          <p-button label="Appliquer" icon="pi pi-link" [loading]="saving()" (onClick)="apply()" />
        </div>
      </div>
    </p-fieldset>
  `,
})
export class HelloAssoWidgetComponent implements OnInit {
  private readonly helloAssoClient = inject(HelloAssoClient);
  private readonly occurrencesClient = inject(OccurrencesClient);
  private readonly store = inject(ReferenceDataStore);
  private readonly messageService = inject(MessageService);

  readonly occurrence = input.required<OccurrenceResponse>();
  readonly occurrenceChange = output<OccurrenceResponse>();
  readonly events = signal<TicketedEventResponse[]>([]);
  readonly saving = signal(false);
  selected: TicketedEventResponse[] = [];

  constructor() {
    effect(() => this.syncSelection(this.occurrence(), this.events()));
  }

  ngOnInit(): void {
    this.helloAssoClient.get_helloasso_events().subscribe({
      next: (events) => this.events.set(events),
      error: (error) =>
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) }),
    });
  }

  apply(): void {
    this.saving.set(true);
    this.occurrencesClient
      .set_occurrence_helloasso_slugs(
        this.occurrence().id,
        new OccurrenceHelloAssoRequest({
          helloasso_slugs: this.selected.map((event) => event.slug),
        }),
      )
      .subscribe({
        next: (occurrence) => {
          this.saving.set(false);
          this.store.upsertOccurrence(occurrence);
          this.occurrenceChange.emit(occurrence);
          this.messageService.add({ severity: 'success', summary: 'Association enregistrée' });
        },
        error: (error) => {
          this.saving.set(false);
          this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
        },
      });
  }

  private syncSelection(occurrence: OccurrenceResponse, events: TicketedEventResponse[]): void {
    this.selected = events.filter((event) => occurrence.helloasso_slugs.includes(event.slug));
  }
}
