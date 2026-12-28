import { Injectable, inject, signal } from '@angular/core';
import { MessageService } from 'primeng/api';
import { Observable } from 'rxjs';

import {
  AttendeeResponse,
  AttendeesClient,
  BulkAssignmentRequest,
  IBulkAssignmentRequest,
} from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';

/** What to do once saved, or refused (the list then shows again what the server has). */
interface Handlers {
  saved: (attendees: AttendeeResponse[]) => void;
  failed: () => void;
}

/** Saves who is in which team and who is staff. Each call gives back every ticket holder of the edition. */
@Injectable()
export class TeamAssignments {
  private readonly client = inject(AttendeesClient);
  private readonly messageService = inject(MessageService);

  readonly saving = signal(false);

  /** `summary` is null for a change that needs no message, or has its own. */
  update(
    occurrenceId: number,
    attendeeIds: string[],
    change: Omit<IBulkAssignmentRequest, 'attendee_ids'>,
    summary: string | null,
    handlers: Handlers,
  ): void {
    if (!attendeeIds.length) return;
    const body = new BulkAssignmentRequest({ attendee_ids: attendeeIds, ...change });
    this.run(this.client.update_attendees(occurrenceId, body), summary, handlers);
  }

  /** Gives a team at random to those who have none, or to everyone again with `reshuffle`. */
  assignRandomly(
    occurrenceId: number,
    reshuffle: boolean,
    summary: string | null,
    handlers: Handlers,
  ): void {
    this.run(this.client.assign_random_teams(occurrenceId, reshuffle), summary, handlers);
  }

  private run(
    request: Observable<AttendeeResponse[]>,
    summary: string | null,
    { saved, failed }: Handlers,
  ): void {
    this.saving.set(true);
    request.subscribe({
      next: (attendees) => {
        this.saving.set(false);
        if (summary) this.messageService.add({ severity: 'success', summary });
        saved(attendees);
      },
      error: (error) => {
        this.saving.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
        failed();
      },
    });
  }
}
