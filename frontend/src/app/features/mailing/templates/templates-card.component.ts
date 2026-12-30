import { DatePipe } from '@angular/common';
import { Component, inject, OnInit, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';

import { MailTemplatesClient, MailTemplateSummaryResponse } from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { confirmDelete } from '../../../core/utils/confirm';
import { fromApiDateTime } from '../../../core/utils/dates';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';

/** Configuration › Emails: the email templates, shared by every edition. */
@Component({
  selector: 'app-templates-card',
  imports: [
    TooltipModule,
    DatePipe,
    RouterLink,
    ButtonModule,
    CardModule,
    LoadStateComponent,
    TableModule,
    TagModule,
  ],
  templateUrl: './templates-card.component.html',
})
export class TemplatesCardComponent implements OnInit {
  private readonly client = inject(MailTemplatesClient);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly router = inject(Router);

  readonly scopeTags = { team: 'Aperçu des équipes', edition: "Aperçu de l'édition" };
  readonly templates = signal<MailTemplateSummaryResponse[]>([]);
  readonly state = new LoadState();
  readonly deletingId = signal<number | null>(null);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.state.run(this.client.get_mail_templates(), (templates) => this.templates.set(templates));
  }

  updatedAt(template: MailTemplateSummaryResponse): Date | null {
    return fromApiDateTime(template.updated_at);
  }

  open(template: MailTemplateSummaryResponse): void {
    this.router.navigate(['/mailing/templates', template.id]);
  }

  duplicate(template: MailTemplateSummaryResponse, event: Event): void {
    event.stopPropagation();
    this.router.navigate(['/mailing/templates/new'], { queryParams: { copy: template.id } });
  }

  remove(template: MailTemplateSummaryResponse, event: Event): void {
    event.stopPropagation();
    confirmDelete(this.confirmationService, {
      header: 'Supprimer le modèle',
      message: `Supprimer « ${template.name} » ? Les envois déjà faits en gardent une copie.`,
      accept: () => {
        this.deletingId.set(template.id);
        this.client.delete_mail_template(template.id).subscribe({
          next: () => {
            this.deletingId.set(null);
            this.templates.update((items) => items.filter((item) => item.id !== template.id));
          },
          error: (error) => {
            this.deletingId.set(null);
            this.messages.error(error);
          },
        });
      },
    });
  }
}
