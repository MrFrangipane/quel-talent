import { Injectable, inject, signal } from '@angular/core';
import { Observable } from 'rxjs';

import {
  AttendeeResponse,
  AttendeesClient,
  BulkAssignmentRequest,
  IBulkAssignmentRequest,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';

/** What to do once saved, or refused (the list then shows again what the server has). */
interface Handlers {
  saved: (attendees: AttendeeResponse[]) => void;
  failed: () => void;
}

/** Saves who is in which team and who is staff. Each call gives back every ticket holder of the edition. */
@Injectable()
export class TeamAssignments {
  private readonly client = inject(AttendeesClient);
  private readonly messages = inject(Messages);

  readonly saving = signal(false);

  /** `summary` is null for a change that needs no message, or has its own. */
  update(
    editionId: number,
    attendeeIds: string[],
    change: Omit<IBulkAssignmentRequest, 'attendee_ids'>,
    summary: string | null,
    handlers: Handlers,
  ): void {
    if (!attendeeIds.length) return;
    const body = new BulkAssignmentRequest({ attendee_ids: attendeeIds, ...change });
    this.run(this.client.update_attendees(editionId, body), summary, handlers);
  }

  /** Gives a team at random to those who have none, or to everyone again with `reshuffle`. */
  assignRandomly(
    editionId: number,
    reshuffle: boolean,
    summary: string | null,
    handlers: Handlers,
  ): void {
    this.run(this.client.assign_random_teams(editionId, reshuffle), summary, handlers);
  }

  private run(
    request: Observable<AttendeeResponse[]>,
    summary: string | null,
    { saved, failed }: Handlers,
  ): void {
    this.messages.clear();
    this.saving.set(true);
    request.subscribe({
      next: (attendees) => {
        this.saving.set(false);
        if (summary) this.messages.success(summary);
        saved(attendees);
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error);
        failed();
      },
    });
  }
}
