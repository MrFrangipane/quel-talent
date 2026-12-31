import { computed, DestroyRef, inject, Injectable, NgZone, signal } from '@angular/core';
import { Subject } from 'rxjs';

import { API_BASE_URL } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { ORGANIZATION_SLUG } from '../../core/organization/organization-path';
import { PAGE_ID } from '../../core/utils/page-id';
import { Point } from '../../shared/directives/pan-zoom.directive';
import {
  Hold,
  LiveEvent,
  LiveMessage,
  Participant,
  SavedChange,
  withHold,
  withoutHold,
  withoutPreviewOf,
  withPreview,
} from './moodboard-live-model';
import { BoardItem, Frame } from './moodboard-model';

/** Between two positions of a cursor, or of what is moved. */
const SEND_EVERY = 66;
/** The server lets go of what it hears nothing about for 30 seconds. */
const HOLD_AGAIN_AFTER = 5000;
/** A change that was just saved may be told after its hold is released. */
const SAVED_WITHIN = 500;
const RETRY_FIRST = 1000;
const RETRY_MAX = 30_000;

/** An item someone else holds. */
export interface Holder {
  readonly participant: Participant;
  /** Their name is shown once for all they hold together. */
  readonly first: boolean;
}

interface OwnHold {
  readonly ids: number[];
  saidAt: number;
}

/** The others on the same moodboard: their cursors, what they hold, and what they save. Without a connection the
 * moodboard still works, as it does alone; it is tried again until it comes back. Provided by the widget. */
@Injectable()
export class MoodboardLive {
  private readonly auth = inject(AuthService);
  private readonly zone = inject(NgZone);
  private readonly baseUrl = inject(API_BASE_URL);

  private readonly _others = signal<Participant[]>([]);
  readonly others = this._others.asReadonly();
  private readonly _cursors = signal<ReadonlyMap<number, Point>>(new Map());
  readonly cursors = this._cursors.asReadonly();
  private readonly _holds = signal<Hold[]>([]);
  readonly holds = this._holds.asReadonly();
  /** For long enough to say so. */
  private readonly _lost = signal(false);
  readonly lost = this._lost.asReadonly();

  private readonly holders = computed(() => {
    const participants = new Map(this.others().map((other) => [other.id, other]));
    const holders = new Map<number, Holder>();
    for (const { participant: id, ids } of this.holds()) {
      const participant = participants.get(id);
      if (!participant) continue;
      ids.forEach((item, index) => holders.set(item, { participant, first: !index }));
    }
    return holders;
  });

  /** Connected, for the first time or again: some changes may have been missed. */
  readonly welcomed = new Subject<void>();
  readonly saved = new Subject<SavedChange>();
  /** Someone else was faster. */
  readonly refused = new Subject<{ hold: number; by: Participant | undefined }>();

  private editionId: number | null = null;
  private socket: WebSocket | null = null;
  private welcome = false;
  private failures = 0;
  private retryTimer = 0;

  private readonly own = new Map<number, OwnHold>();
  private lastHold = 0;
  /** The latest of each, to be sent when it is time. */
  private readonly waiting = new Map<'cursor' | 'move', LiveMessage>();
  private sendTimer = 0;

  constructor() {
    inject(DestroyRef).onDestroy(() => this.stop());
  }

  // ── Connection ──────────────────────────────────────────

  follow(editionId: number): void {
    this.stop();
    this.editionId = editionId;
    this.zone.runOutsideAngular(() => this.connect());
  }

  private stop(): void {
    this.editionId = null;
    clearTimeout(this.retryTimer);
    clearTimeout(this.sendTimer);
    this.sendTimer = 0;
    this.waiting.clear();
    this.own.clear();
    this.failures = 0;
    this._lost.set(false);
    const { socket } = this;
    this.forgetOthers();
    socket?.close();
  }

  private forgetOthers(): void {
    this.socket = null;
    this.welcome = false;
    this._others.set([]);
    this._cursors.set(new Map());
    this._holds.set([]);
  }

  private connect(): void {
    const token = this.auth.getToken();
    if (!token || !ORGANIZATION_SLUG) return;
    const path = `/api/v1/editions/${this.editionId}/moodboard/live`;
    const url = new URL(path, this.baseUrl || window.location.origin);
    url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
    const socket = new WebSocket(url);
    this.socket = socket;
    const organization = ORGANIZATION_SLUG;
    socket.onopen = () => {
      const hello: LiveMessage = { type: 'hello', token, organization, page: PAGE_ID };
      socket.send(JSON.stringify(hello));
    };
    socket.onmessage = ({ data }) => {
      if (socket === this.socket) this.receive(JSON.parse(data));
    };
    socket.onclose = ({ code }) => {
      if (socket !== this.socket) return; // another edition was opened
      this.forgetOthers();
      this.failures += 1;
      const refused = code >= 4400 && code < 4500;
      if (refused || this.failures > 1) this._lost.set(true);
      if (refused) return; // it would be again
      const delay = Math.min(RETRY_MAX, RETRY_FIRST * 2 ** (this.failures - 1));
      // Not everyone at once when the server comes back.
      this.retryTimer = window.setTimeout(() => this.connect(), delay * (0.5 + Math.random() / 2));
    };
  }

  private receive(event: LiveEvent): void {
    switch (event.type) {
      case 'welcome':
        this.welcome = true;
        this.failures = 0;
        this._lost.set(false);
        this._others.set(event.participants);
        this._holds.set(event.holds.map((hold) => ({ ...hold, preview: null })));
        this.own.forEach((_, hold) => this.sayHold(hold));
        this.welcomed.next();
        break;
      case 'joined':
        this._others.update((others) => [...others, event.participant]);
        break;
      case 'left':
        this._others.update((others) => others.filter(({ id }) => id !== event.participant));
        this._holds.update((holds) =>
          holds.filter((hold) => hold.participant !== event.participant),
        );
        this.setCursor(event.participant, null);
        break;
      case 'cursor':
        this.setCursor(event.participant, event.at);
        break;
      case 'held':
        this._holds.update((holds) => withHold(holds, event));
        break;
      case 'refused':
        this.own.delete(event.hold);
        this.refused.next({
          hold: event.hold,
          by: this.others().find(({ id }) => id === event.by),
        });
        break;
      case 'dragged':
        this._holds.update((holds) => withPreview(holds, event, { by: event.by }));
        break;
      case 'resized':
        this._holds.update((holds) => withPreview(holds, event, { frame: event.frame }));
        break;
      case 'released':
        this.released(event);
        break;
      case 'moved':
        this._holds.update((holds) =>
          withoutPreviewOf(
            holds,
            event.items.map(({ id }) => id),
          ),
        );
        this.saved.next(event);
        break;
      default:
        this.saved.next(event);
    }
  }

  private released(which: { participant: number; hold: number }): void {
    const remove = () => this._holds.update((holds) => withoutHold(holds, which));
    const hold = this.holds().find(
      (other) => other.participant === which.participant && other.hold === which.hold,
    );
    // Otherwise they would go back to their old place for an instant.
    if (hold?.preview) setTimeout(remove, SAVED_WITHIN);
    else remove();
  }

  private setCursor(participant: number, at: Point | null): void {
    this._cursors.update((cursors) => {
      const next = new Map(cursors);
      if (at) next.set(participant, at);
      else next.delete(participant);
      return next;
    });
  }

  // ── What is done here ───────────────────────────────────

  /** Null: out of the canvas. */
  point(at: Point | null): void {
    this.sendSoon('cursor', { type: 'cursor', at });
  }

  holder({ id }: BoardItem): Holder | undefined {
    return id === null ? undefined : this.holders().get(id);
  }

  /** Before the server agrees, so as not to wait: see `refused`. Those still being sent are unknown to the others. */
  hold(items: BoardItem[]): number {
    const hold = ++this.lastHold;
    this.own.set(hold, { ids: items.flatMap(({ id }) => (id === null ? [] : [id])), saidAt: 0 });
    this.sayHold(hold);
    return hold;
  }

  isHeldHere(id: number): boolean {
    return [...this.own.values()].some(({ ids }) => ids.includes(id));
  }

  isHolding(): boolean {
    return this.own.size > 0;
  }

  /** Something is still being done with it. */
  keep(hold: number): void {
    const own = this.own.get(hold);
    if (own && Date.now() - own.saidAt > HOLD_AGAIN_AFTER) this.sayHold(hold);
  }

  drag(hold: number, x: number, y: number): void {
    this.keep(hold);
    this.sendSoon('move', { type: 'drag', hold, by: { x, y } });
  }

  resize(hold: number, frame: Frame): void {
    this.keep(hold);
    this.sendSoon('move', { type: 'resize', hold, frame });
  }

  release(hold: number): void {
    if (!this.own.delete(hold)) return;
    const move = this.waiting.get('move');
    if (move && 'hold' in move && move.hold === hold) this.waiting.delete('move');
    this.send({ type: 'release', hold });
  }

  private sayHold(hold: number): void {
    const own = this.own.get(hold)!;
    if (!own.ids.length) return;
    own.saidAt = Date.now();
    this.send({ type: 'hold', hold, ids: own.ids });
  }

  private sendSoon(kind: 'cursor' | 'move', message: LiveMessage): void {
    if (!this.others().length) return; // nobody to see it
    this.waiting.set(kind, message);
    if (!this.sendTimer) this.zone.runOutsideAngular(() => this.flush());
  }

  private flush(): void {
    this.sendTimer = 0;
    if (!this.waiting.size) return;
    this.waiting.forEach((message) => this.send(message));
    this.waiting.clear();
    this.sendTimer = window.setTimeout(() => this.flush(), SEND_EVERY);
  }

  private send(message: LiveMessage): void {
    if (this.welcome && this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify(message));
    }
  }
}
