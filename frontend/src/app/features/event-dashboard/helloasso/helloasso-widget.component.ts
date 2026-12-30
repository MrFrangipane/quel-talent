import { Component, effect, inject, input, OnInit, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { FieldsetModule } from 'primeng/fieldset';
import { MultiSelectModule } from 'primeng/multiselect';

import {
  HelloAssoClient,
  EditionHelloAssoRequest,
  EditionResponse,
  EditionsClient,
  TicketedEventResponse,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';

@Component({
  selector: 'app-helloasso-widget',
  imports: [FormsModule, ButtonModule, FieldsetModule, LoadStateComponent, MultiSelectModule],
  template: `
    <p-fieldset legend="Associer à des évènements HelloAsso">
      <app-load-state
        class="flex flex-column gap-3 mx-auto"
        style="max-width: 28rem"
        [state]="state"
        shape="text"
        (retry)="load()"
      >
        <ng-template>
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
            <p-button
              label="Appliquer"
              icon="pi pi-link"
              [loading]="saving()"
              (onClick)="apply()"
            />
          </div>
        </ng-template>
      </app-load-state>
    </p-fieldset>
  `,
})
export class HelloAssoWidgetComponent implements OnInit {
  private readonly helloAssoClient = inject(HelloAssoClient);
  private readonly editionsClient = inject(EditionsClient);
  private readonly store = inject(ReferenceDataStore);
  private readonly messages = inject(Messages);

  readonly edition = input.required<EditionResponse>();
  readonly editionChange = output<EditionResponse>();
  readonly events = signal<TicketedEventResponse[]>([]);
  readonly state = new LoadState();
  readonly saving = signal(false);
  selected: TicketedEventResponse[] = [];

  constructor() {
    effect(() => this.syncSelection(this.edition(), this.events()));
  }

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.state.run(this.helloAssoClient.get_helloasso_events(), (events) =>
      this.events.set(events),
    );
  }

  apply(): void {
    this.messages.clear();
    this.saving.set(true);
    this.editionsClient
      .set_edition_helloasso_slugs(
        this.edition().id,
        new EditionHelloAssoRequest({
          helloasso_slugs: this.selected.map((event) => event.slug),
        }),
      )
      .subscribe({
        next: (edition) => {
          this.saving.set(false);
          this.store.upsertEdition(edition);
          this.editionChange.emit(edition);
          this.messages.success('Association enregistrée');
        },
        error: (error) => {
          this.saving.set(false);
          this.messages.error(error);
        },
      });
  }

  private syncSelection(edition: EditionResponse, events: TicketedEventResponse[]): void {
    this.selected = events.filter((event) => edition.helloasso_slugs.includes(event.slug));
  }
}
