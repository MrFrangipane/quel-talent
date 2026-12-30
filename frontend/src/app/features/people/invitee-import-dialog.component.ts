import { Component, inject, input, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { TextareaModule } from 'primeng/textarea';

import {
  InviteeImportRequest,
  InviteeImportResponse,
  InviteesClient,
} from '../../core/api/api-client';
import { plural } from '../../core/utils/plural';
import { Messages } from '../../core/messages.service';
import { DialogDirective } from '../../shared/directives/dialog.directive';
import { readImportFile } from '../mailing/contacts/contacts-model';
import { DialogFooterComponent } from '../../shared/components/dialog-footer.component';

/** Paste a list (or pick a CSV file) and add it to the invite list, then show what happened. */
@Component({
  selector: 'app-invitee-import-dialog',
  imports: [
    DialogFooterComponent,
    FormsModule,
    DialogDirective,
    ButtonModule,
    DialogModule,
    InputTextModule,
    MessageModule,
    TextareaModule,
  ],
  templateUrl: './invitee-import-dialog.component.html',
})
export class InviteeImportDialogComponent {
  private readonly client = inject(InviteesClient);
  private readonly messages = inject(Messages);

  readonly visible = model(false);
  readonly editionId = input.required<number>();
  readonly groups = input<string[]>([]);
  /** After an import that added or found people: the page reloads its list. */
  readonly imported = output<void>();

  readonly plural = plural;
  readonly text = signal('');
  readonly group = signal('');
  readonly fileName = signal('');
  readonly saving = signal(false);
  readonly result = signal<InviteeImportResponse | null>(null);

  async pick(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    this.fileName.set(file.name);
    this.text.set(await readImportFile(file));
  }

  save(): void {
    this.saving.set(true);
    const body = new InviteeImportRequest({ text: this.text(), group: this.group().trim() });
    this.client.import_invitees(this.editionId(), body).subscribe({
      next: (result) => {
        this.saving.set(false);
        this.result.set(result);
        this.imported.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error);
      },
    });
  }

  reset(): void {
    this.result.set(null);
    this.text.set('');
    this.fileName.set('');
  }

  close(): void {
    this.visible.set(false);
    this.reset();
    this.group.set('');
  }
}
