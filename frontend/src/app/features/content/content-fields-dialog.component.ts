import {
  Component,
  computed,
  effect,
  inject,
  input,
  model,
  output,
  signal,
  untracked,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';

import {
  ContentClient,
  ContentFieldRequest,
  ContentFieldResponse,
  ContentFieldsRequest,
  ContentScope,
  FieldType,
} from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';
import { BackClosesDialogDirective } from '../../shared/directives/back-closes-dialog.directive';
import { FIELD_TYPES } from './content-model';

interface Row {
  scope: ContentScope;
  /** None: added here, not saved yet. */
  key?: string;
  label: string;
  type: FieldType;
}

/** The facts an edition asks for, on top of what every sheet has. For whoever writes the templates. */
@Component({
  selector: 'app-content-fields-dialog',
  imports: [
    FormsModule,
    BackClosesDialogDirective,
    ButtonModule,
    DialogModule,
    InputTextModule,
    SelectModule,
  ],
  template: `
    <p-dialog
      header="Champs des fiches"
      [modal]="true"
      [draggable]="false"
      [visible]="visible()"
      (visibleChange)="visible.set($event)"
      appBackCloses
      [unsavedChanges]="dirty()"
      styleClass="phone-fullscreen"
      [style]="{ width: '46rem' }"
      [focusOnShow]="false"
    >
      <form class="flex flex-column gap-4" (ngSubmit)="save()">
        <span class="text-sm text-color-secondary">
          Toutes les fiches ont déjà un nom, des couleurs, une bannière, un logo et une description.
          Renommer un champ ne change pas sa variable : les modèles continuent de marcher.
        </span>
        @for (list of lists; track list.scope) {
          <section class="flex flex-column gap-2">
            <h3 class="m-0 text-base">{{ list.title }}</h3>
            @for (row of rows(); track row; let index = $index) {
              @if (row.scope === list.scope) {
                <div class="flex flex-wrap align-items-center gap-2">
                  <input
                    pInputText
                    class="p-inputtext-sm flex-1"
                    style="min-width: 10rem"
                    maxlength="100"
                    placeholder="Ex. Biome"
                    aria-label="Nom du champ"
                    [name]="'label-' + index"
                    [ngModel]="row.label"
                    (change)="touch()"
                    (ngModelChange)="row.label = $event; touch()"
                  />
                  <p-select
                    [name]="'type-' + index"
                    [options]="typesFor(row)"
                    optionLabel="label"
                    optionValue="value"
                    [ngModel]="row.type"
                    (ngModelChange)="row.type = $event; touch()"
                    ariaLabel="Type du champ"
                    size="small"
                    appendTo="body"
                  />
                  <code class="text-xs text-color-secondary variable">{{
                    row.key ? '{{ ' + row.scope + '.' + row.key + ' }}' : 'nouvelle variable'
                  }}</code>
                  <div class="flex">
                    <p-button
                      icon="pi pi-arrow-up"
                      size="small"
                      severity="secondary"
                      [text]="true"
                      [disabled]="previous(index) < 0"
                      [ariaLabel]="'Monter ' + row.label"
                      (onClick)="moveUp(index)"
                    />
                    <p-button
                      icon="pi pi-times"
                      size="small"
                      severity="secondary"
                      [text]="true"
                      [ariaLabel]="'Supprimer ' + row.label"
                      (onClick)="remove(row)"
                    />
                  </div>
                </div>
              }
            }
            <div>
              <p-button
                label="Ajouter un champ"
                icon="pi pi-plus"
                size="small"
                severity="secondary"
                [outlined]="true"
                (onClick)="add(list.scope)"
              />
            </div>
          </section>
        }
        <div class="flex justify-content-end gap-2">
          <p-button
            label="Annuler"
            severity="secondary"
            [text]="true"
            (onClick)="visible.set(false)"
          />
          <p-button
            type="submit"
            label="Enregistrer"
            [disabled]="!complete()"
            [loading]="saving()"
          />
        </div>
      </form>
    </p-dialog>
  `,
  styles: `
    .variable {
      width: 11rem;
      overflow-wrap: anywhere;
    }
  `,
})
export class ContentFieldsDialogComponent {
  private readonly client = inject(ContentClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);

  readonly occurrenceId = input.required<number>();
  readonly fields = input.required<ContentFieldResponse[]>();
  readonly visible = model(false);
  readonly saved = output<ContentFieldResponse[]>();

  readonly lists = [
    { scope: ContentScope.Team, title: 'Fiches des équipes' },
    { scope: ContentScope.Edition, title: "Fiche de l'édition" },
  ];
  readonly rows = signal<Row[]>([]);
  readonly saving = signal(false);
  private readonly original = signal('');
  readonly dirty = computed(
    () => this.visible() && JSON.stringify(this.rows()) !== this.original(),
  );
  readonly complete = computed(() => this.rows().every(({ label }) => label.trim()));

  constructor() {
    effect(() => {
      if (!this.visible()) return;
      untracked(() => {
        this.rows.set(
          this.fields().map(({ scope, key, label, type }) => ({ scope, key, label, type })),
        );
        this.original.set(JSON.stringify(this.rows()));
      });
    });
  }

  /** The rows keep their identity (and the focused field its cursor); only the list changes. */
  touch(): void {
    this.rows.update((rows) => [...rows]);
  }

  /** A saved image or link holds an address: it cannot become a text, nor the opposite. */
  typesFor(row: Row): typeof FIELD_TYPES {
    if (!row.key) return FIELD_TYPES;
    const texts = [FieldType.Text, FieldType.Long_text];
    return FIELD_TYPES.filter(({ value }) =>
      texts.includes(row.type) ? texts.includes(value) : value === row.type,
    );
  }

  add(scope: ContentScope): void {
    this.rows.update((rows) => [...rows, { scope, label: '', type: FieldType.Text }]);
  }

  /** Index of the field above in the same list, -1 for the first. */
  previous(index: number): number {
    const rows = this.rows();
    for (let i = index - 1; i >= 0; i--) if (rows[i].scope === rows[index].scope) return i;
    return -1;
  }

  moveUp(index: number): void {
    const above = this.previous(index);
    if (above < 0) return;
    this.rows.update((rows) => {
      const moved = [...rows];
      [moved[above], moved[index]] = [moved[index], moved[above]];
      return moved;
    });
  }

  remove(row: Row): void {
    const drop = () => this.rows.update((rows) => rows.filter((other) => other !== row));
    if (!row.key) return drop();
    this.confirmationService.confirm({
      header: 'Supprimer un champ',
      message:
        `Supprimer « ${row.label} » des fiches ? Les modèles qui utilisent ` +
        `${row.scope}.${row.key} ne pourront plus être envoyés pour cette édition.`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: drop,
    });
  }

  save(): void {
    if (!this.complete() || this.saving()) return;
    this.saving.set(true);
    const request = new ContentFieldsRequest({
      fields: this.rows().map((row) => new ContentFieldRequest({ ...row })),
    });
    this.client.save_content_fields(this.occurrenceId(), request).subscribe({
      next: (fields) => {
        this.saving.set(false);
        this.visible.set(false);
        this.saved.emit(fields);
        this.messageService.add({ severity: 'success', summary: 'Champs enregistrés' });
      },
      error: (error) => {
        this.saving.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }
}
