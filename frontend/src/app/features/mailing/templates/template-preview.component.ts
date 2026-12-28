import { Component, effect, inject, input, model, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { MessageModule } from 'primeng/message';
import { SelectModule } from 'primeng/select';
import { SelectButtonModule } from 'primeng/selectbutton';

import { InviteesClient, MailPreviewResponse } from '../../../core/api/api-client';
import { CurrentOccurrenceStore } from '../../../core/current-occurrence.store';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { MailFrameComponent } from '../mail-frame.component';
import { ContactOption, contactOptions } from './contact-options';

/** The template rendered for a real contact of the current occurrence (or example values). */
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
  template: `
    <div class="flex flex-column gap-2">
      <div class="flex flex-wrap align-items-center gap-2">
        @if (occurrencePicker()) {
          <p-button
            [label]="occurrenceLabel() || 'Choisir une édition'"
            icon="pi pi-calendar"
            size="small"
            severity="secondary"
            [outlined]="true"
            (onClick)="current.openPicker()"
          />
        }
        <p-select
          [options]="contacts()"
          [ngModel]="contactKey()"
          (ngModelChange)="contactKey.set($event)"
          optionValue="contactKey"
          [optionLabel]="'label'"
          [filter]="true"
          filterBy="label"
          [showClear]="true"
          placeholder="Première personne"
          [disabled]="!current.occurrence()"
          size="small"
          appendTo="body"
          styleClass="flex-1"
          style="min-width: 12rem"
        />
        <p-selectbutton
          [options]="views"
          [(ngModel)]="view"
          optionLabel="label"
          optionValue="value"
          [allowEmpty]="false"
          size="small"
        />
      </div>

      @if (!current.occurrence()) {
        <p class="font-italic text-color-secondary m-0">
          Choisissez une édition pour voir l'email tel qu'un participant le recevra.
        </p>
      } @else if (preview(); as mail) {
        @if (mail.errors.length && !showErrors()) {
          <p class="font-italic text-color-secondary m-0">Corrigez le modèle pour voir l'aperçu.</p>
        } @else if (mail.errors.length) {
          <p-message severity="error" styleClass="w-full">
            <ul class="m-0 pl-3">
              @for (error of mail.errors; track $index) {
                <li class="white-space-pre-wrap">{{ error }}</li>
              }
            </ul>
          </p-message>
        } @else {
          <div class="text-sm">
            <span class="text-color-secondary">Objet :&nbsp;</span>
            <span class="font-semibold">{{ mail.subject }}</span>
          </div>
          @if (!mail.recipient) {
            <div class="text-xs font-italic text-color-secondary">
              Aucun participant pour l'instant : valeurs d'exemple.
            </div>
          }
          @if (mail.missing.length) {
            <div class="text-xs text-orange-600">Vide dans cet email : {{ missing(mail) }}</div>
          }
          @if (view() === 'html') {
            <app-mail-frame [html]="mail.html" height="36rem" />
          } @else {
            <pre
              class="m-0 p-3 border-1 surface-border border-round text-sm white-space-pre-wrap overflow-auto"
              style="height: 36rem"
              >{{ mail.text }}</pre>
          }
        }
      }
    </div>
  `,
})
export class TemplatePreviewComponent {
  readonly current = inject(CurrentOccurrenceStore);
  private readonly references = inject(ReferenceDataStore);
  private readonly inviteesClient = inject(InviteesClient);

  readonly preview = input<MailPreviewResponse | null>(null);
  /** Off when the page shows the template's errors itself (the editor, under the textarea). */
  readonly showErrors = input(true);
  /** Off when the occurrence is fixed by the page (the send wizard). */
  readonly occurrencePicker = input(true);
  /** The contact to render for (`invitee:<id>` or `attendee:<id>`); null: the first one. */
  readonly contactKey = model<string | null>(null);

  readonly views = [
    { label: 'Email', value: 'html' },
    { label: 'Texte brut', value: 'text' },
  ];
  readonly view = signal<'html' | 'text'>('html');
  readonly contacts = signal<ContactOption[]>([]);

  constructor() {
    this.references.load();
    effect(() => {
      const occurrence = this.current.occurrence();
      this.contactKey.set(null);
      this.contacts.set([]);
      if (!occurrence) return;
      this.inviteesClient
        .get_invitees(occurrence.id)
        .subscribe((response) => this.contacts.set(contactOptions(response)));
    });
  }

  missing(mail: MailPreviewResponse): string {
    return mail.missing
      .map(({ source, label }) =>
        source ? `${source}, ${label}` : "l'équipe (cette personne n'en a pas)",
      )
      .join(' · ');
  }

  occurrenceLabel(): string {
    const occurrence = this.current.occurrence();
    return occurrence ? this.references.occurrenceLabel(occurrence.id) : '';
  }
}
