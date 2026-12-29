import { Component, inject, input, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { TextareaModule } from 'primeng/textarea';

import {
  InviteeImportRequest,
  InviteeImportResponse,
  InviteesClient,
} from '../../../core/api/api-client';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';
import { plural } from '../mailing-model';
import { readImportFile } from './contacts-model';

/** Paste a list (or pick a CSV file) and add it to the invite list, then show what happened. */
@Component({
  selector: 'app-invitee-import-dialog',
  imports: [
    FormsModule,
    BackClosesDialogDirective,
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
  private readonly messageService = inject(MessageService);

  readonly visible = model(false);
  readonly occurrenceId = input.required<number>();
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
    this.client.import_invitees(this.occurrenceId(), body).subscribe({
      next: (result) => {
        this.saving.set(false);
        this.result.set(result);
        this.imported.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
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
