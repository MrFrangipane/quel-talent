import {
  Component,
  computed,
  effect,
  input,
  model,
  output,
  signal,
  untracked,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AutoCompleteModule } from 'primeng/autocomplete';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';

import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { plural } from '../../../core/utils/plural';
import { DialogFooterComponent } from '../../../shared/components/dialog-footer.component';
import { FormSnapshot } from '../../../core/utils/form-snapshot';

/** What the group is asked for: people already invited, or ticket holders about to be. */
export type GroupRequest =
  | {
      kind: 'change';
      inviteeIds: number[];
      /** The group they are all in (empty: none); null when they are in different ones. */
      current: string | null;
    }
  | { kind: 'add'; attendeeIds: string[] };

/** The group of one or several people, picked among the existing ones or typed. */
@Component({
  selector: 'app-invitee-group-dialog',
  imports: [
    DialogFooterComponent,
    FormsModule,
    DialogDirective,
    AutoCompleteModule,
    CheckboxModule,
    DialogModule,
  ],
  templateUrl: './invitee-group-dialog.component.html',
})
export class InviteeGroupDialogComponent {
  /** Who the group is for; null closes the dialog. */
  readonly request = model<GroupRequest | null>(null);
  readonly groups = input<string[]>([]);
  readonly saving = input(false);
  /** The group chosen (empty for none). The parent saves it, then closes the dialog. */
  readonly applied = output<string>();

  readonly maxLength = 64;
  readonly text = signal('');
  readonly none = signal(false);
  readonly suggestions = signal<string[]>([]);

  readonly adding = computed(() => this.request()?.kind === 'add');
  readonly title = computed(() => {
    const request = this.request();
    if (!request) return '';
    return request.kind === 'add'
      ? `Ajouter ${plural(request.attendeeIds.length, 'personne')} aux invités`
      : `Changer le groupe de ${plural(request.inviteeIds.length, 'personne')}`;
  });
  /** The group they share; null when they are in several, or not invited yet. */
  private readonly current = computed(() => {
    const request = this.request();
    return request?.kind === 'change' ? request.current : null;
  });
  readonly placeholder = computed(() =>
    !this.adding() && this.current() === null ? 'Plusieurs groupes' : 'Choisir ou saisir un groupe',
  );
  /** "No group" is a choice of its own: an empty field never takes people out of their group. */
  readonly canClear = computed(() => !this.adding() && this.current() !== '');
  readonly valid = computed(() => {
    if (this.adding() || this.none()) return true;
    const group = this.text().trim();
    return !!group && group !== this.current();
  });

  readonly snapshot = new FormSnapshot(() => [this.text(), this.none()]);

  constructor() {
    effect(() => {
      if (!this.request()) return;
      untracked(() => {
        this.text.set(this.current() ?? '');
        this.none.set(false);
        this.snapshot.take();
      });
    });
  }

  /** The button asks with an empty query: every group, whatever the field holds. */
  suggest(query: string): void {
    const search = query.trim().toLowerCase();
    this.suggestions.set(this.groups().filter((group) => group.toLowerCase().includes(search)));
  }

  submit(): void {
    if (!this.valid() || this.saving()) return;
    this.applied.emit(this.none() ? '' : this.text().trim());
  }
}
