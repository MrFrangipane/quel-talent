import { CurrencyPipe } from '@angular/common';
import {
  Component,
  computed,
  effect,
  inject,
  input,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
import { AccordionModule } from 'primeng/accordion';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DatePickerModule } from 'primeng/datepicker';
import { FileSelectEvent, FileUpload, FileUploadModule } from 'primeng/fileupload';
import { FloatLabelModule } from 'primeng/floatlabel';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { ListboxModule } from 'primeng/listbox';
import { MessageModule } from 'primeng/message';
import { SelectModule } from 'primeng/select';

import {
  EventResponse,
  ExpenseProofsClient,
  IncomeProofsClient,
  OccurrenceResponse,
} from '../../core/api/api-client';
import { Observable } from 'rxjs';

import { CurrentOccurrenceStore } from '../../core/current-occurrence.store';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { showAlert } from '../../core/utils/alert';
import { apiErrorMessage } from '../../core/utils/api-error';
import { toApiDate } from '../../core/utils/dates';
import { NoTouchAutofocusDirective } from '../directives/no-touch-autofocus.directive';

const MAX_FILE_SIZE = 15 * 1024 * 1024;

/** Expense or income submission in three steps (event → occurrence → details + file). */
@Component({
  selector: 'app-proof-submit-form',
  imports: [
    NoTouchAutofocusDirective,
    CurrencyPipe,
    FormsModule,
    AccordionModule,
    ButtonModule,
    CheckboxModule,
    DatePickerModule,
    FileUploadModule,
    FloatLabelModule,
    InputNumberModule,
    InputTextModule,
    ListboxModule,
    MessageModule,
    SelectModule,
  ],
  template: `
    <p-accordion [(value)]="activePanel">
      <p-accordion-panel value="event">
        <p-accordion-header>
          <div class="flex justify-content-between align-items-center gap-3 w-full mr-2">
            <span>Evènement</span>
            <span class="text-color-secondary text-right"
              >{{ event()?.emoji }} {{ event()?.name }}</span
            >
          </div>
        </p-accordion-header>
        <p-accordion-content>
          <p-listbox
            [options]="store.events()"
            [ngModel]="event()"
            (ngModelChange)="onEventChange($event)"
            styleClass="w-full"
          >
            <ng-template #item let-item>{{ item.emoji }} {{ item.name }}</ng-template>
          </p-listbox>
        </p-accordion-content>
      </p-accordion-panel>

      <p-accordion-panel value="occurrence">
        <p-accordion-header>
          <div class="flex justify-content-between align-items-center gap-3 w-full mr-2">
            <span>Occurrence</span>
            <span class="text-color-secondary text-right">{{ occurrence()?.name }}</span>
          </div>
        </p-accordion-header>
        <p-accordion-content>
          <p-listbox
            [options]="occurrences()"
            optionLabel="name"
            [ngModel]="occurrence()"
            (ngModelChange)="onOccurrenceChange($event)"
            emptyMessage="Choisissez d'abord un évènement"
            styleClass="w-full"
          />
        </p-accordion-content>
      </p-accordion-panel>

      <p-accordion-panel value="details">
        <p-accordion-header>
          <div class="flex justify-content-between align-items-center gap-3 w-full mr-2">
            <span>Détails</span>
            <span class="text-color-secondary text-right">
              {{ description }}
              @if (amount) {
                ({{ amount | currency: 'EUR' }})
              }
            </span>
          </div>
        </p-accordion-header>
        <p-accordion-content>
          <div class="flex flex-column gap-4 pt-4">
            <p-floatlabel>
              <input pInputText id="submit-description" class="w-full" [(ngModel)]="description" />
              <label for="submit-description">Description</label>
            </p-floatlabel>
            <div class="grid">
              <div class="col-12 md:col-6 pt-4">
                <p-floatlabel>
                  <p-select
                    inputId="submit-department"
                    [options]="store.departments()"
                    optionValue="id"
                    [(ngModel)]="departmentId"
                    [showClear]="kind() === 'income'"
                    appendTo="body"
                    styleClass="w-full"
                  >
                    <ng-template #selectedItem let-item
                      ><i class="pi {{ item.icon }} mr-2"></i>{{ item.name }}</ng-template
                    >
                    <ng-template #item let-item
                      ><i class="pi {{ item.icon }} mr-2"></i>{{ item.name }}</ng-template
                    >
                  </p-select>
                  <label for="submit-department">
                    {{ kind() === 'income' ? 'Pôle (optionnel)' : 'Pôle' }}
                  </label>
                </p-floatlabel>
                @if (kind() === 'income') {
                  <small class="block mt-1 text-color-secondary">
                    Vide : recette générale (billetterie, subvention…). Un pôle seulement s'il peut
                    réutiliser cet argent (merch, bar…).
                  </small>
                }
              </div>
              <div class="col-12 md:col-6 pt-4">
                <p-floatlabel>
                  <p-select
                    inputId="submit-type"
                    [options]="types()"
                    optionValue="id"
                    [(ngModel)]="typeId"
                    appendTo="body"
                    styleClass="w-full"
                  >
                    <ng-template #selectedItem let-item
                      ><i class="pi {{ item.icon }} mr-2"></i>{{ item.name }}</ng-template
                    >
                    <ng-template #item let-item
                      ><i class="pi {{ item.icon }} mr-2"></i>{{ item.name }}</ng-template
                    >
                  </p-select>
                  <label for="submit-type">Type</label>
                </p-floatlabel>
              </div>
              <div class="col-12 md:col-6 pt-4">
                <p-floatlabel>
                  <p-input-number
                    inputId="submit-amount"
                    [(ngModel)]="amount"
                    mode="currency"
                    currency="EUR"
                    locale="fr-FR"
                    [fluid]="true"
                  />
                  <label for="submit-amount">Montant</label>
                </p-floatlabel>
              </div>
              <div class="col-12 md:col-6 pt-4">
                <p-floatlabel>
                  <p-date-picker
                    inputId="submit-date"
                    [(ngModel)]="date"
                    [readonlyInput]="true"
                    [showButtonBar]="true"
                    dateFormat="dd/mm/yy"
                    appendTo="body"
                    [fluid]="true"
                  />
                  <label for="submit-date">Date</label>
                </p-floatlabel>
              </div>
            </div>
            @if (kind() === 'expense') {
              <div class="flex align-items-center">
                <p-checkbox inputId="submit-internal" [binary]="true" [(ngModel)]="isInternal" />
                <label for="submit-internal" class="ml-2">
                  Dépense interne (faite avec le compte de l'asso)
                </label>
              </div>
            }
            <p-fileupload
              #fileUpload
              mode="basic"
              [auto]="false"
              chooseLabel="Choisir un justificatif..."
              chooseIcon="pi pi-upload"
              accept="image/png,image/jpeg,image/jpg,application/pdf"
              [maxFileSize]="maxFileSize"
              invalidFileSizeMessageSummary="Fichier trop volumineux"
              invalidFileSizeMessageDetail="15 Mo maximum"
              (onSelect)="onFileSelect($event)"
              (onClear)="file = null"
            />
            <div class="flex justify-content-center">
              <p-button
                size="large"
                severity="contrast"
                label="Envoyer"
                icon="pi pi-arrow-right"
                iconPos="right"
                [loading]="sending()"
                (onClick)="send()"
              />
            </div>
          </div>
        </p-accordion-content>
      </p-accordion-panel>
    </p-accordion>
  `,
})
export class ProofSubmitFormComponent implements OnInit {
  readonly store = inject(ReferenceDataStore);
  private readonly current = inject(CurrentOccurrenceStore);
  private readonly expenseClient = inject(ExpenseProofsClient);
  private readonly incomeClient = inject(IncomeProofsClient);
  private readonly confirmationService = inject(ConfirmationService);

  readonly kind = input<'expense' | 'income'>('expense');
  readonly fileUpload = viewChild<FileUpload>('fileUpload');

  readonly maxFileSize = MAX_FILE_SIZE;
  /** The current event / occurrence (context bar): changing them here changes it everywhere. */
  readonly event = this.current.event;
  readonly occurrence = this.current.occurrence;
  readonly occurrences = computed(() => this.store.occurrencesOf(this.event()?.id));
  readonly types = computed(() =>
    this.kind() === 'expense' ? this.store.expenseTypes() : this.store.incomeTypes(),
  );
  readonly sending = signal(false);

  activePanel: string | number | null = 'event';
  description = '';
  departmentId: number | null = null;
  typeId: number | null = null;
  amount: number | null = null;
  date: Date | null = null;
  isInternal = false;
  file: File | null = null;

  constructor() {
    // With a current occurrence, both choice steps stay collapsed (their headers show the
    // choice) and the form opens on the details.
    effect(() => {
      if (this.current.occurrence()) this.activePanel = 'details';
    });
  }

  ngOnInit(): void {
    this.store.load();
  }

  onEventChange(event: EventResponse | null): void {
    // Preselects the occurrence when the event has only one.
    this.current.selectEvent(event);
    if (event) this.activePanel = this.occurrence() ? 'details' : 'occurrence';
  }

  onOccurrenceChange(occurrence: OccurrenceResponse | null): void {
    this.current.selectOccurrence(occurrence);
    if (occurrence) this.activePanel = 'details';
  }

  onFileSelect(event: FileSelectEvent): void {
    this.file = event.currentFiles[0] ?? null;
  }

  send(): void {
    const missing = [
      !this.event() && 'Évènement',
      !this.occurrence() && 'Occurrence',
      (!this.description.trim() ||
        (!this.departmentId && this.kind() === 'expense') ||
        !this.typeId ||
        !this.amount ||
        this.amount <= 0 ||
        !this.date) &&
        'Détails',
      !this.file && 'Fichier justificatif',
    ].filter(Boolean);
    if (missing.length) {
      showAlert(
        this.confirmationService,
        'Formulaire incomplet',
        `Les éléments suivants sont obligatoires :<br> - ${missing.join('<br> - ')}`,
      );
      return;
    }

    const file = { data: this.file!, fileName: this.file!.name };
    const date = toApiDate(this.date!);
    const request: Observable<unknown> =
      this.kind() === 'expense'
        ? this.expenseClient.submit_expense_proof(
            this.event()!.id,
            this.occurrence()!.id,
            this.departmentId!,
            this.typeId!,
            this.amount!,
            date,
            this.description.trim(),
            file,
            this.isInternal,
          )
        : this.incomeClient.submit_income_proof(
            this.event()!.id,
            this.occurrence()!.id,
            this.typeId!,
            this.amount!,
            date,
            this.description.trim(),
            file,
            this.departmentId,
          );

    this.sending.set(true);
    request.subscribe({
      next: () => {
        this.sending.set(false);
        this.reset();
        showAlert(
          this.confirmationService,
          'Succès',
          this.kind() === 'expense' ? 'Dépense enregistrée !' : 'Recette enregistrée !',
          { icon: 'pi pi-check' },
        );
      },
      error: (error) => {
        this.sending.set(false);
        showAlert(this.confirmationService, 'Echec', apiErrorMessage(error));
      },
    });
  }

  /** Ready for the next proof of the same occurrence. */
  private reset(): void {
    this.activePanel = this.occurrence() ? 'details' : 'event';
    this.description = '';
    this.departmentId = null;
    this.typeId = null;
    this.amount = null;
    this.date = null;
    this.isInternal = false;
    this.file = null;
    this.fileUpload()?.clear();
  }
}
