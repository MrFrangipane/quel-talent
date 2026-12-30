import { Component, computed, effect, inject, input, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';

import {
  PlanningMemberResponse,
  VolunteerRequest,
  VolunteerResponse,
  VolunteersClient,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { EmojiPickerComponent } from '../../shared/components/emoji-picker.component';
import { PERSON_EMOJIS } from '../../shared/emoji-suggestions';
import { DialogDirective } from '../../shared/directives/dialog.directive';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import { PersonBadgeComponent } from './person-badge.component';
import { searchKey } from './planning-model';
import { DialogFooterComponent } from '../../shared/components/dialog-footer.component';
import { FormSnapshot } from '../../core/utils/form-snapshot';
import { SearchFieldComponent } from '../../shared/components/search-field.component';

interface VolunteerForm {
  id: number | null;
  name: string;
  emoji: string;
  userId: string | null;
  isArchived: boolean;
}

/** The volunteers of the organization: the list, then the form of one of them in its place. */
@Component({
  selector: 'app-volunteers-dialog',
  imports: [
    TooltipModule,
    SearchFieldComponent,
    DialogFooterComponent,
    FormsModule,
    DialogDirective,
    NoTouchAutofocusDirective,
    ButtonModule,
    CheckboxModule,
    DialogModule,
    InputTextModule,
    SelectModule,
    TagModule,
    PersonBadgeComponent,
    EmojiPickerComponent,
  ],
  templateUrl: './volunteers-dialog.component.html',
})
export class VolunteersDialogComponent {
  private readonly client = inject(VolunteersClient);
  private readonly messages = inject(Messages);

  readonly visible = model.required<boolean>();
  readonly volunteers = input.required<VolunteerResponse[]>();
  /** Members who are not a volunteer yet. */
  readonly members = input.required<PlanningMemberResponse[]>();
  readonly saved = output<void>();

  readonly suggestions = PERSON_EMOJIS;
  readonly search = signal('');
  readonly form = signal<VolunteerForm | null>(null);
  readonly saving = signal(false);

  /** Archived ones last. */
  readonly shown = computed(() => {
    const search = searchKey(this.search());
    return this.volunteers()
      .filter((item) => searchKey(item.name).includes(search))
      .sort((a, b) => Number(a.is_archived) - Number(b.is_archived));
  });
  /** The accounts still free, and the one already linked. */
  readonly accounts = computed(() => {
    const edited = this.volunteers().find((item) => item.id === this.form()?.id);
    const free = this.members().map((item) => ({ id: item.user_id, name: item.name }));
    return edited?.user_id
      ? [{ id: edited.user_id, name: edited.account_name || 'Compte sans nom' }, ...free]
      : free;
  });
  readonly homonym = computed(() => {
    const form = this.form();
    if (!form?.name.trim()) return false;
    const key = searchKey(form.name);
    return this.volunteers().some((item) => item.id !== form.id && searchKey(item.name) === key);
  });

  readonly snapshot = new FormSnapshot(() => this.form());
  readonly closeForm = () => this.form.set(null);

  constructor() {
    effect(() => {
      if (!this.visible()) return;
      this.form.set(null);
      this.search.set('');
    });
  }

  add(): void {
    const name = this.shown().length ? '' : this.search().trim();
    this.form.set({ id: null, name, emoji: '', userId: null, isArchived: false });
    this.snapshot.take();
  }

  edit(volunteer: VolunteerResponse): void {
    this.form.set({
      id: volunteer.id,
      name: volunteer.name,
      emoji: volunteer.emoji,
      userId: volunteer.user_id ?? null,
      isArchived: volunteer.is_archived,
    });
    this.snapshot.take();
  }

  update<K extends keyof VolunteerForm>(field: K, value: VolunteerForm[K]): void {
    this.form.update((form) => form && { ...form, [field]: value });
  }

  save(): void {
    const form = this.form();
    if (!form?.name.trim() || this.saving()) return;
    const body = new VolunteerRequest({
      name: form.name,
      emoji: form.emoji,
      user_id: form.userId ?? undefined,
      is_archived: form.isArchived,
    });
    this.saving.set(true);
    const request =
      form.id === null
        ? this.client.create_volunteer(body)
        : this.client.update_volunteer(form.id, body);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.form.set(null);
        this.search.set('');
        this.saved.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error);
      },
    });
  }
}
