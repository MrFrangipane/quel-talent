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
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';

import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';
import { plural } from '../mailing-model';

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
    FormsModule,
    BackClosesDialogDirective,
    AutoCompleteModule,
    ButtonModule,
    CheckboxModule,
    DialogModule,
  ],
  template: `
    <p-dialog
      [header]="title()"
      [modal]="true"
      [visible]="!!request()"
      (visibleChange)="!$event && request.set(null)"
      appBackCloses
      styleClass="phone-fullscreen phone-fullscreen--md"
      [focusOnShow]="false"
    >
      <form class="flex flex-column gap-3" (ngSubmit)="submit()">
        <div class="flex flex-column gap-1">
          <label for="group-name" class="text-sm font-semibold">
            {{ adding() ? 'Groupe (facultatif)' : 'Groupe' }}
          </label>
          <p-autocomplete
            inputId="group-name"
            name="group"
            [ngModel]="text()"
            (ngModelChange)="text.set($event ?? '')"
            [suggestions]="suggestions()"
            (completeMethod)="suggest($event.query)"
            [dropdown]="groups().length > 0"
            dropdownAriaLabel="Voir tous les groupes"
            [showEmptyMessage]="false"
            [placeholder]="placeholder()"
            [maxlength]="maxLength"
            [disabled]="none()"
            [fluid]="true"
            appendTo="body"
          />
        </div>
        @if (canClear()) {
          <div class="flex align-items-center gap-2">
            <p-checkbox
              inputId="group-none"
              name="none"
              [binary]="true"
              [ngModel]="none()"
              (ngModelChange)="none.set($event)"
            />
            <label for="group-none" class="text-sm">Sans groupe</label>
          </div>
        }
        <div class="flex justify-content-end gap-2">
          <p-button
            type="button"
            label="Annuler"
            severity="secondary"
            [text]="true"
            (onClick)="request.set(null)"
          />
          <p-button
            type="submit"
            [label]="adding() ? 'Ajouter' : 'Appliquer'"
            [disabled]="!valid()"
            [loading]="saving()"
          />
        </div>
      </form>
    </p-dialog>
  `,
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

  constructor() {
    effect(() => {
      if (!this.request()) return;
      untracked(() => {
        this.text.set(this.current() ?? '');
        this.none.set(false);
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
