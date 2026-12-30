import { Component, input } from '@angular/core';
import { MessageModule } from 'primeng/message';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';

import {
  MailMissingValueResponse,
  MailRecipientsSummaryResponse,
} from '../../../core/api/api-client';
import { plural } from '../../../core/utils/plural';

/** Who will receive the email, and what would stop the sending. */
@Component({
  selector: 'app-recipients-summary',
  imports: [MessageModule, TableModule, TagModule],
  templateUrl: './recipients-summary.component.html',
})
export class RecipientsSummaryComponent {
  readonly plural = plural;
  readonly summary = input.required<MailRecipientsSummaryResponse>();

  describe({ source, label, recipient_count: count }: MailMissingValueResponse): string {
    const people = plural(count, 'personne');
    if (!source) return `${people} ${count > 1 ? "n'ont" : "n'a"} pas d'équipe`;
    return `${source} : ${label} vide (${people})`;
  }
}
