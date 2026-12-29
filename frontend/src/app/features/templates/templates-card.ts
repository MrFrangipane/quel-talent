import { computed, Directive, inject, signal } from '@angular/core';
import { ConfirmationService } from 'primeng/api';
import { Observable } from 'rxjs';

import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { CardTexts, EditableCard } from '../admin/components/shared/editable-card';

export interface Template {
  id: number;
  name: string;
  lines: unknown[];
}

export interface TemplateForm<TLine> {
  name: string;
  lines: TLine[];
}

/** What the cards of prepared lists share. `app-templates-card-view` shows them. */
@Directive()
export abstract class TemplatesCard<TItem extends Template, TLine> extends EditableCard<
  TItem,
  TemplateForm<TLine>
> {
  private readonly confirmationService = inject(ConfirmationService);

  private readonly initial = signal('');
  /** Changes each time the dialog opens: the editor of the lines starts afresh. */
  readonly opening = signal(0);
  readonly changed = computed(() => JSON.stringify(this.form()) !== this.initial());
  readonly valid = computed(
    () => !!this.form().name.trim() && this.form().lines.every((line) => this.isLineValid(line)),
  );

  constructor() {
    super();
    inject(ReferenceDataStore).load(); // the pôles
  }

  protected abstract emptyLine(): TLine;
  protected abstract toLine(line: TItem['lines'][number]): TLine;
  protected abstract delete(id: number): Observable<void>;
  /** What an edition keeps once the list is deleted. */
  protected abstract readonly kept: string;

  protected isLineValid(_line: TLine): boolean {
    return true;
  }

  protected texts(): CardTexts {
    return {
      loadFailed: 'Impossible de charger les listes',
      created: 'Liste créée',
      updated: 'Liste mise à jour',
      saveFailed: "Impossible d'enregistrer la liste",
    };
  }

  protected emptyForm(): TemplateForm<TLine> {
    return { name: '', lines: [this.emptyLine()] };
  }

  protected toForm(item: TItem): TemplateForm<TLine> {
    return { name: item.name, lines: item.lines.map((line) => this.toLine(line)) };
  }

  override openNew(): void {
    super.openNew();
    this.onOpened();
  }

  override openEdit(item: TItem): void {
    super.openEdit(item);
    this.onOpened();
  }

  private onOpened(): void {
    this.initial.set(JSON.stringify(this.form()));
    this.opening.update((count) => count + 1);
  }

  confirmDelete(item: TItem): void {
    this.confirmationService.confirm({
      header: 'Supprimer la liste',
      message: `Supprimer « ${item.name} » ? ${this.kept}`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () =>
        this.delete(item.id).subscribe({
          next: () => {
            this.toast('success', 'Liste supprimée');
            this.load();
          },
          error: (error) => this.toast('error', apiErrorMessage(error)),
        }),
    });
  }
}
