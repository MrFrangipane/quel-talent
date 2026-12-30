import { computed, inject, Injectable, signal } from '@angular/core';
import { Observable, forkJoin, map } from 'rxjs';

import {
  AttendeeResponse,
  AttendeesClient,
  InviteeResponse,
  InviteesClient,
  InviteesResponse,
  MailCampaignsClient,
  MailContactResponse,
  MailContactsResponse,
  Permission,
  TeamResponse,
  TeamsClient,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { LoadState } from '../../core/utils/load-state';
import { toPerson, withAssignments } from './people-model';

interface Loaded {
  teams: TeamResponse[];
  contacts: MailContactsResponse;
  /** Null for those who may not see the invite list. */
  invitees: InviteesResponse | null;
}

/** The people of the edition shown in Personnes, as the server has them. One per widget. */
@Injectable()
export class PeopleStore {
  private readonly authService = inject(AuthService);
  private readonly attendeesClient = inject(AttendeesClient);
  private readonly teamsClient = inject(TeamsClient);
  private readonly campaignsClient = inject(MailCampaignsClient);
  private readonly inviteesClient = inject(InviteesClient);

  /** Sees the invitees and writes to people; others only get the ticket holders and their teams. */
  readonly managesInvitees = computed(
    () =>
      this.authService.can(Permission.Manage_invitees) &&
      this.authService.can(Permission.Manage_mailing),
  );

  readonly editionId = signal(0);
  readonly data = signal<MailContactsResponse | null>(null);
  readonly invitees = signal<InviteesResponse | null>(null);
  readonly teams = signal<TeamResponse[]>([]);
  readonly state = new LoadState();

  readonly contacts = computed(() => this.data()?.contacts ?? []);
  /** Oldest first, so the columns read in the order the emails went out. */
  readonly series = computed(() => [...(this.data()?.series ?? [])].reverse());
  readonly groups = computed(() => this.invitees()?.groups ?? []);
  /** Every ticket is one row: an invitee's, or its holder's. */
  readonly ticketCount = computed(
    () => this.contacts().filter((contact) => contact.attendee_id).length,
  );
  readonly unassignedCount = computed(
    () => this.contacts().filter((contact) => contact.attendee_id && !contact.team_id).length,
  );
  readonly invitedCount = computed(() => this.invitees()?.invitees.length ?? 0);
  readonly invitedEmails = computed(
    () => new Set((this.invitees()?.invitees ?? []).map((invitee) => invitee.email)),
  );
  /** HelloAsso only knows the buyer's email: a friend's ticket carries it. */
  readonly inviteeByEmail = computed(
    () =>
      new Map(
        this.contacts()
          .filter((contact) => contact.invitee_id)
          .map((contact) => [contact.email, contact]),
      ),
  );
  readonly toCheckIds = computed(
    () => new Set((this.invitees()?.to_check ?? []).map((check) => check.invitee_id)),
  );

  private readonly inviteeById = computed(
    () => new Map((this.invitees()?.invitees ?? []).map((invitee) => [invitee.id, invitee])),
  );

  /** Shows another edition: nothing of the previous one stays. */
  open(editionId: number): void {
    this.editionId.set(editionId);
    this.data.set(null);
    this.invitees.set(null);
    this.teams.set([]);
    this.state.reset();
    this.load();
  }

  load(): void {
    const id = this.editionId();
    if (!id) return;
    const teams = this.teamsClient.get_teams(id);
    const request: Observable<Loaded> = this.managesInvitees()
      ? forkJoin({
          teams,
          contacts: this.campaignsClient.get_mail_contacts(id),
          invitees: this.inviteesClient.get_invitees(id),
        })
      : forkJoin({ teams, attendees: this.attendeesClient.get_attendees(id) }).pipe(
          map(({ teams, attendees }) => ({
            teams,
            contacts: new MailContactsResponse({
              series: [],
              contacts: attendees.map((attendee) => toPerson(attendee, teams)),
            }),
            invitees: null,
          })),
        );
    this.state.run(request, ({ teams, contacts, invitees }) => {
      this.teams.set(teams);
      this.data.set(contacts);
      this.invitees.set(invitees);
    });
  }

  /** The rows with the teams and staff flags just saved, without loading everything again. */
  showAssignments(attendees: AttendeeResponse[]): void {
    this.data.update(
      (data) =>
        data &&
        new MailContactsResponse({
          ...data,
          contacts: withAssignments(data.contacts, attendees, this.teams()),
        }),
    );
  }

  inviteeOf(contact: MailContactResponse): InviteeResponse | null {
    return contact.invitee_id ? (this.inviteeById().get(contact.invitee_id) ?? null) : null;
  }
}
