import { Directive, inject, linkedSignal, OnInit, signal } from '@angular/core';
import { Observable } from 'rxjs';

import { Messages } from '../../../../core/messages.service';
import { FormSnapshot } from '../../../../core/utils/form-snapshot';
import { LoadState } from '../../../../core/utils/load-state';

/** Messages of a card, when a request fails. */
export interface CardTexts {
  loadFailed: string;
  saveFailed: string;
}

/**
 * What the admin cards share: a list, and a dialog to create or edit one of its items.
 * A card gives the calls and the form; the loading, saving and messages are done here.
 */
@Directive()
export abstract class EditableCard<TItem, TForm extends object> implements OnInit {
  protected readonly messages = inject(Messages);

  readonly items = signal<TItem[]>([]);
  readonly state = new LoadState();
  readonly saving = signal(false);
  readonly dialogVisible = signal(false);
  /** The item open in the dialog; null when creating one. */
  readonly editing = signal<TItem | null>(null);
  readonly form = linkedSignal<TForm>(() => this.emptyForm());
  readonly snapshot = new FormSnapshot(() => this.form());

  protected abstract texts(): CardTexts;
  protected abstract emptyForm(): TForm;
  protected abstract toForm(item: TItem): TForm;
  protected abstract fetch(): Observable<TItem[]>;
  /** Creates the item, or updates `editing`. */
  protected abstract send(form: TForm, editing: TItem | null): Observable<TItem>;

  /** Hooks for the cards whose items are also kept in the reference data. */
  protected onLoaded(_items: TItem[]): void {}
  protected onSaved(_item: TItem): void {}

  protected readonly loadsAtStart: boolean = true;

  ngOnInit(): void {
    if (this.loadsAtStart) this.load();
  }

  load(): void {
    this.state.run(
      this.fetch(),
      (items) => {
        this.items.set(items);
        this.onLoaded(items);
      },
      { fallback: this.texts().loadFailed },
    );
  }

  openNew(): void {
    this.editing.set(null);
    this.form.set(this.emptyForm());
    this.snapshot.take();
    this.dialogVisible.set(true);
  }

  openEdit(item: TItem): void {
    this.editing.set(item);
    this.form.set(this.toForm(item));
    this.snapshot.take();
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
        this.onSaved(item);
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error, { fallback: this.texts().saveFailed });
      },
    });
  }
}
