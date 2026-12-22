import { Directive, inject, linkedSignal, OnInit, signal } from '@angular/core';
import { MessageService } from 'primeng/api';
import { Observable } from 'rxjs';

import { apiErrorMessage } from '../../../../core/utils/api-error';

/** Messages of a card, e.g. « Pôle créé ». */
export interface CardTexts {
  loadFailed: string;
  created: string;
  updated: string;
  saveFailed: string;
}

/**
 * What the admin cards share: a list, and a dialog to create or edit one of its items.
 * A card gives the calls and the form; the loading, saving and messages are done here.
 */
@Directive()
export abstract class EditableCard<TItem, TForm extends object> implements OnInit {
  private readonly messageService = inject(MessageService);

  readonly items = signal<TItem[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly dialogVisible = signal(false);
  /** The item open in the dialog; null when creating one. */
  readonly editing = signal<TItem | null>(null);
  readonly form = linkedSignal<TForm>(() => this.emptyForm());

  protected abstract texts(): CardTexts;
  protected abstract emptyForm(): TForm;
  protected abstract toForm(item: TItem): TForm;
  protected abstract fetch(): Observable<TItem[]>;
  /** Creates the item, or updates `editing`. */
  protected abstract send(form: TForm, editing: TItem | null): Observable<TItem>;

  /** Hooks for the cards whose items are also kept in the reference data. */
  protected onLoaded(_items: TItem[]): void {}
  protected onSaved(_item: TItem): void {}

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.fetch().subscribe({
      next: (items) => {
        this.items.set(items);
        this.onLoaded(items);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast('error', apiErrorMessage(error, this.texts().loadFailed));
      },
    });
  }

  openNew(): void {
    this.editing.set(null);
    this.form.set(this.emptyForm());
    this.dialogVisible.set(true);
  }

  openEdit(item: TItem): void {
    this.editing.set(item);
    this.form.set(this.toForm(item));
    this.dialogVisible.set(true);
  }

  updateForm<K extends keyof TForm>(field: K, value: TForm[K]): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }

  save(): void {
    const editing = this.editing();
    this.saving.set(true);
    this.send(this.form(), editing).subscribe({
      next: (item) => {
        this.saving.set(false);
        this.dialogVisible.set(false);
        this.toast('success', editing ? this.texts().updated : this.texts().created);
        this.onSaved(item);
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast('error', apiErrorMessage(error, this.texts().saveFailed));
      },
    });
  }

  protected toast(severity: 'success' | 'error', summary: string): void {
    this.messageService.add({ severity, summary, life: 3000 });
  }
}
