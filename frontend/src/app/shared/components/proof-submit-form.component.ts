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
import { AccordionModule } from 'primeng/accordion';
import { ButtonModule } from 'primeng/button';
import { FileSelectEvent, FileUpload, FileUploadModule } from 'primeng/fileupload';
import { ListboxModule } from 'primeng/listbox';
import { MessageModule } from 'primeng/message';

import {
  EventResponse,
  ExpenseProofsClient,
  IncomeProofsClient,
  EditionResponse,
} from '../../core/api/api-client';
import { Observable } from 'rxjs';

import { CurrentEditionStore } from '../../core/current-edition.store';
import { Messages } from '../../core/messages.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { toApiDate } from '../../core/utils/dates';
import { ProofDraft } from './proof-draft';
import { LoadStateComponent } from './load-state.component';
import { ProofDraftFieldsComponent } from './proof-draft-fields.component';

const MAX_FILE_SIZE = 15 * 1024 * 1024;

/** Expense or income submission in three steps (event → edition → details + file). */
@Component({
  selector: 'app-proof-submit-form',
  imports: [
    CurrencyPipe,
    FormsModule,
    AccordionModule,
    ButtonModule,
    FileUploadModule,
    ListboxModule,
    MessageModule,
    LoadStateComponent,
    ProofDraftFieldsComponent,
  ],
  templateUrl: './proof-submit-form.component.html',
})
export class ProofSubmitFormComponent implements OnInit {
  readonly store = inject(ReferenceDataStore);
  private readonly current = inject(CurrentEditionStore);
  private readonly expenseClient = inject(ExpenseProofsClient);
  private readonly incomeClient = inject(IncomeProofsClient);
  private readonly messages = inject(Messages);

  readonly kind = input<'expense' | 'income'>('expense');
  readonly fileUpload = viewChild<FileUpload>('fileUpload');

  readonly maxFileSize = MAX_FILE_SIZE;
  /** The current event / edition (context bar): changing them here changes it everywhere. */
  readonly event = this.current.event;
  readonly edition = this.current.edition;
  readonly editions = computed(() => this.store.editionsOf(this.event()?.id));
  readonly sending = signal(false);
  readonly sendTried = signal(false);

  activePanel: string | number | null = 'event';
  readonly draft = signal(new ProofDraft());
  file: File | null = null;

  constructor() {
    // With a current edition, both choice steps stay collapsed (their headers show the
    // choice) and the form opens on the details.
    effect(() => {
      if (this.current.edition()) this.activePanel = 'details';
    });
  }

  ngOnInit(): void {
    this.store.load();
  }

  onEventChange(event: EventResponse | null): void {
    // Preselects the edition when the event has only one.
    this.current.selectEvent(event);
    if (event) this.activePanel = this.edition() ? 'details' : 'edition';
  }

  onEditionChange(edition: EditionResponse | null): void {
    this.current.selectEdition(edition);
    if (edition) this.activePanel = 'details';
  }

  onFileSelect(event: FileSelectEvent): void {
    this.file = event.currentFiles[0] ?? null;
  }

  /** What is still to fill in, listed above the button once it was tried. */
  missing(): string[] {
    const missing: string[] = [];
    if (!this.event()) missing.push('évènement');
    if (!this.edition()) missing.push('édition');
    if (!this.draft().isComplete(this.kind())) missing.push('détails');
    if (!this.file) missing.push('justificatif');
    return missing;
  }

  send(): void {
    this.sendTried.set(true);
    if (this.missing().length) return;

    const file = { data: this.file!, fileName: this.file!.name };
    const draft = this.draft();
    const date = toApiDate(draft.date!);
    const request: Observable<unknown> =
      this.kind() === 'expense'
        ? this.expenseClient.submit_expense_proof(
            this.event()!.id,
            this.edition()!.id,
            draft.departmentId!,
            draft.typeId!,
            draft.amount!,
            date,
            draft.description.trim(),
            file,
            draft.isInternal,
          )
        : this.incomeClient.submit_income_proof(
            this.event()!.id,
            this.edition()!.id,
            draft.typeId!,
            draft.amount!,
            date,
            draft.description.trim(),
            file,
            draft.departmentId,
          );

    this.messages.clear();
    this.sending.set(true);
    request.subscribe({
      next: () => {
        this.sending.set(false);
        this.messages.success(
          this.kind() === 'expense' ? 'Dépense enregistrée' : 'Recette enregistrée',
          draft.description.trim(),
        );
        this.reset();
      },
      error: (error) => {
        this.sending.set(false);
        this.messages.error(error);
      },
    });
  }

  /** Ready for the next proof of the same edition. */
  private reset(): void {
    this.activePanel = this.edition() ? 'details' : 'event';
    this.draft.set(new ProofDraft());
    this.sendTried.set(false);
    this.file = null;
    this.fileUpload()?.clear();
  }
}
