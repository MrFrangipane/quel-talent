import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { SortEvent } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { CheckboxModule } from 'primeng/checkbox';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { ToggleSwitchModule } from 'primeng/toggleswitch';
import { TooltipModule } from 'primeng/tooltip';

import {
  Role,
  UpdateUserRequest,
  UserResponse,
  UsersClient,
} from '../../../../core/api/api-client';
import { Messages } from '../../../../core/messages.service';
import { AuthService } from '../../../../core/auth/auth.service';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { LoadState } from '../../../../core/utils/load-state';
import { LoadStateComponent } from '../../../../shared/components/load-state.component';
import { EditDialogComponent } from '../shared/edit-dialog.component';
import { FormSnapshot } from '../../../../core/utils/form-snapshot';
import { LOCALE } from '../../../../core/utils/locale';

interface UserForm {
  name: string;
  surname: string;
  roles: Role[];
  isActive: boolean;
}

const ROLE_LABELS: Record<Role, string> = {
  [Role.Staff]: 'Membre',
  [Role.Organizer]: 'Organisateur',
  [Role.Communication]: 'Communication',
  [Role.Accountant]: 'Comptable',
  [Role.Admin]: 'Admin',
};

const ROLE_HINTS: Record<Role, string> = {
  [Role.Staff]: 'Ses dépenses ; voit les évènements et le total des budgets',
  [Role.Organizer]:
    'Éditions, participants, équipes, questionnaires, contenu et responsables de pôle',
  [Role.Communication]: "Invités, envois et modèles d'emails, contenu et équipes",
  [Role.Accountant]: 'Dépenses, recettes, budgets et ventes ; et tout ce que fait un organisateur',
  [Role.Admin]: 'Tout dans cette organisation, dont ses utilisateurs et sa configuration',
};

@Component({
  selector: 'app-users-card',
  imports: [
    TooltipModule,
    FormsModule,
    ButtonModule,
    CardModule,
    CheckboxModule,
    InputTextModule,
    LoadStateComponent,
    TableModule,
    TagModule,
    ToggleSwitchModule,
    EditDialogComponent,
  ],
  templateUrl: './users-card.component.html',
})
export class UsersCardComponent implements OnInit {
  private readonly client = inject(UsersClient);
  private readonly store = inject(ReferenceDataStore);
  private readonly authService = inject(AuthService);
  private readonly messages = inject(Messages);

  readonly roles = [Role.Staff, Role.Organizer, Role.Communication, Role.Accountant, Role.Admin];
  readonly roleLabels = ROLE_LABELS;
  readonly roleHints = ROLE_HINTS;
  readonly items = signal<UserResponse[]>([]);
  readonly state = new LoadState();
  readonly sendingTestEmail = signal(false);
  readonly dialogVisible = signal(false);
  readonly editing = signal<UserResponse | null>(null);
  readonly saving = signal(false);
  readonly form = signal<UserForm>({ name: '', surname: '', roles: [], isActive: true });
  readonly snapshot = new FormSnapshot(() => this.form());
  readonly isSelf = computed(() => this.editing()?.id === this.authService.currentUser()?.id);

  roleLabel(role: string): string {
    return ROLE_LABELS[role as Role] ?? role;
  }

  ngOnInit(): void {
    this.load();
  }

  // ── Data ──
  load(): void {
    this.state.run(this.client.get_users(), (users) => this.items.set(users), {
      fallback: 'Impossible de charger les utilisateurs',
    });
  }

  /** Empty cells come last in both directions: accounts that never logged in have no email. */
  sort(event: SortEvent): void {
    const field = event.field as 'email' | 'name' | 'surname';
    const order = event.order ?? 1;
    event.data?.sort((a: UserResponse, b: UserResponse) => {
      if (!a[field] || !b[field]) return Number(!a[field]) - Number(!b[field]);
      return order * a[field].localeCompare(b[field], LOCALE);
    });
  }

  openEdit(user: UserResponse): void {
    this.editing.set(user);
    this.form.set({
      name: user.name,
      surname: user.surname,
      roles: [...user.roles],
      isActive: user.is_active,
    });
    this.snapshot.take();
    this.dialogVisible.set(true);
  }

  updateForm<K extends keyof UserForm>(field: K, value: UserForm[K]): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }

  toggleRole(role: Role, enabled: boolean): void {
    this.form.update((form) => ({
      ...form,
      roles: enabled
        ? [...new Set([...form.roles, role])]
        : form.roles.filter((item) => item !== role),
    }));
  }

  save(): void {
    const user = this.editing();
    if (!user) return;
    const form = this.form();
    this.saving.set(true);
    this.client
      .update_user(
        user.id,
        new UpdateUserRequest({
          name: form.name.trim(),
          surname: form.surname.trim(),
          roles: form.roles,
          is_active: form.isActive,
        }),
      )
      .subscribe({
        next: (updated) => {
          this.saving.set(false);
          this.dialogVisible.set(false);
          this.items.update((items) =>
            items.map((item) => (item.id === updated.id ? updated : item)),
          );
          this.store.users.set(this.items());
        },
        error: (error) => {
          this.saving.set(false);
          this.messages.error(error, { fallback: "Impossible de mettre à jour l'utilisateur" });
        },
      });
  }

  sendTestEmail(): void {
    this.messages.clear();
    this.sendingTestEmail.set(true);
    this.client.send_test_email().subscribe({
      next: (response) => {
        this.sendingTestEmail.set(false);
        this.messages.success('Email de test envoyé', `À ${response.recipients.join(', ')}`);
      },
      error: (error) => {
        this.sendingTestEmail.set(false);
        this.messages.error(error, { fallback: "Impossible d'envoyer l'email de test" });
      },
    });
  }
}
