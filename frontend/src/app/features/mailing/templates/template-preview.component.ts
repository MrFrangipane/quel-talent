import { Component, effect, inject, input, model, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { MessageModule } from 'primeng/message';
import { SelectModule } from 'primeng/select';
import { SelectButtonModule } from 'primeng/selectbutton';

import { InviteesClient, MailPreviewResponse } from '../../../core/api/api-client';
import { CurrentEditionStore } from '../../../core/current-edition.store';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { MailFrameComponent } from '../mail-frame.component';
import { ContactOption, contactOptions } from './contact-options';

/** The template rendered for a real contact of the current edition (or example values). */
@Component({
  selector: 'app-template-preview',
  imports: [
    FormsModule,
    ButtonModule,
    MessageModule,
    SelectModule,
    SelectButtonModule,
    MailFrameComponent,
  ],
  templateUrl: './template-preview.component.html',
})
export class TemplatePreviewComponent {
  readonly current = inject(CurrentEditionStore);
  private readonly references = inject(ReferenceDataStore);
  private readonly inviteesClient = inject(InviteesClient);

  readonly preview = input<MailPreviewResponse | null>(null);
  /** Off when the page shows the template's errors itself (the editor, under the textarea). */
  readonly showErrors = input(true);
  /** Off when the edition is fixed by the page (the send wizard). */
  readonly editionPicker = input(true);
  /** The contact to render for (`invitee:<id>` or `attendee:<id>`); null: the first one. */
  readonly contactKey = model<string | null>(null);

  readonly views = [
    { label: 'Email', value: 'html' },
    { label: 'Texte brut', value: 'text' },
  ];
  readonly view = signal<'html' | 'text'>('html');
  readonly contacts = signal<ContactOption[]>([]);
  readonly contactsFailed = signal(false);

  constructor() {
    this.references.load();
    effect(() => {
      const edition = this.current.edition();
      this.contactKey.set(null);
      this.contacts.set([]);
      this.contactsFailed.set(false);
      if (!edition) return;
      this.inviteesClient.get_invitees(edition.id).subscribe({
        next: (response) => this.contacts.set(contactOptions(response)),
        error: () => this.contactsFailed.set(true),
      });
    });
  }

  missing(mail: MailPreviewResponse): string {
    return mail.missing
      .map(({ source, label }) =>
        source ? `${source}, ${label}` : "l'équipe (cette personne n'en a pas)",
      )
      .join(' · ');
  }

  editionLabel(): string {
    const edition = this.current.edition();
    return edition ? this.references.editionLabel(edition.id) : '';
  }
}
