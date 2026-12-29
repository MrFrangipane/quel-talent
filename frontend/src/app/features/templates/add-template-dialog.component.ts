import { Component, computed, input, linkedSignal, model, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { SelectModule } from 'primeng/select';

import { DepartmentResponse } from '../../core/api/api-client';
import { BackClosesDialogDirective } from '../../shared/directives/back-closes-dialog.directive';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import { Template } from './templates-card';

/** What a line of the list becomes in the edition. */
export interface PreviewRow {
  title: string;
  /** « samedi 31 octobre (Jour J) » */
  when: string;
  isPast: boolean;
  department?: DepartmentResponse;
  /** Whatever else is worth reading before adding it. */
  details?: string[];
  note?: string;
  /** The edition already has it. */
  exists: boolean;
  /** How many it makes: a mission may be cut into shifts. */
  count: number;
}

/** Chooses a prepared list, and what to add from it. Its host loads the lists and creates what is chosen. */
@Component({
  selector: 'app-add-template-dialog',
  imports: [
    FormsModule,
    RouterLink,
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    ButtonModule,
    CheckboxModule,
    DialogModule,
    ProgressSpinnerModule,
    SelectModule,
  ],
  templateUrl: './add-template-dialog.component.html',
})
export class AddTemplateDialogComponent<TTemplate extends Template> {
  readonly visible = model.required<boolean>();
  /** Null while they load. */
  readonly templates = input.required<TTemplate[] | null>();
  readonly template = model.required<TTemplate | null>();
  /** Chiefs are only offered what is for their pôles. */
  readonly rows = input.required<PreviewRow[]>();
  /** « tâche », « mission » */
  readonly noun = input.required<string>();
  readonly editsAll = input.required<boolean>();
  readonly saving = input.required<boolean>();
  /** The indexes of the rows to add. */
  readonly add = output<Set<number>>();

  readonly hiddenCount = computed(() => (this.template()?.lines.length ?? 0) - this.rows().length);
  /** What the edition already has is not added twice, unless asked for. */
  readonly checked = linkedSignal(
    () => new Set(this.rows().flatMap((row, index) => (row.exists ? [] : [index]))),
  );
  readonly addLabel = computed(() => {
    const count = this.rows().reduce(
      (total, row, index) => total + (this.checked().has(index) ? row.count : 0),
      0,
    );
    return `Ajouter ${count} ${this.noun()}${count > 1 ? 's' : ''}`;
  });

  toggle(index: number, isChecked: boolean): void {
    this.checked.update((checked) => {
      const next = new Set(checked);
      if (isChecked) next.add(index);
      else next.delete(index);
      return next;
    });
  }

  toggleAll(): void {
    const all = this.checked().size < this.rows().length;
    this.checked.set(new Set(all ? this.rows().keys() : []));
  }
}

interface Named {
  title: string;
  department_id?: number;
}

/** « Courses » for the bar is not « Courses » for the décor, but may be the one no pôle was given to. */
export function isSameLine(existing: Named, line: Named): boolean {
  const sameTitle = existing.title.localeCompare(line.title, 'fr', { sensitivity: 'base' }) === 0;
  const oneHasNone = existing.department_id == null || line.department_id == null;
  return sameTitle && (oneHasNone || existing.department_id === line.department_id);
}
