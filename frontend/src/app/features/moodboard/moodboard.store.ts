import { computed, DestroyRef, inject, Injectable, signal } from '@angular/core';
import {
  catchError,
  concatMap,
  defer,
  EMPTY,
  finalize,
  mergeMap,
  Observable,
  Subject,
  Subscription,
  switchMap,
  tap,
  timer,
} from 'rxjs';

import {
  FrameRequest,
  MoodboardClient,
  MoodboardColorRequest,
  MoodboardFrameRequest,
  MoodboardFramesRequest,
  MoodboardItemKind,
  MoodboardItemResponse,
  MoodboardItemsRequest,
  MoodboardTextRequest,
  NewMoodboardRectangleRequest,
  NewMoodboardTextRequest,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { LoadState } from '../../core/utils/load-state';
import { MoodboardHistory } from './moodboard-history';
import { MoodboardLive } from './moodboard-live';
import { Participant, SavedChange } from './moodboard-live-model';
import {
  BoardImage,
  BoardItem,
  BoardRectangle,
  BoardText,
  Frame,
  isImage,
  isRectangle,
  isText,
  ReadImage,
  sameFrame,
  toBoardItem,
} from './moodboard-model';

export interface Edit {
  readonly before: BoardItem;
  readonly after: BoardItem;
}

interface Creation {
  editionId: number;
  item: BoardItem;
  request: Observable<MoodboardItemResponse>;
  /** What the user calls it, in an error. */
  name?: string;
}

interface Change {
  editionId: number;
  /** Of the items it changes. */
  ids: number[];
  request: Observable<void>;
}

const REQUESTS_AT_ONCE = 3;
/** The server answers just before it really saves; and several reasons to refresh often come together. */
const REFRESH_AFTER = 300;

function sameContent(a: BoardItem, b: BoardItem): boolean {
  if (isRectangle(a)) return isRectangle(b) && a.color === b.color;
  if (isText(a)) return isText(b) && a.text === b.text && a.size === b.size;
  return true; // an image never changes
}

/** The items of a moodboard: shows each change at once, saves it, and can undo it. Shows those of the others too,
 * except on what is being changed here. Provided by the widget, which handles the canvas and the selection. */
@Injectable()
export class MoodboardStore {
  private readonly client = inject(MoodboardClient);
  private readonly messages = inject(Messages);
  private readonly destroyRef = inject(DestroyRef);
  private readonly live = inject(MoodboardLive);

  readonly state = new LoadState();
  private readonly _items = signal<BoardItem[]>([]);
  readonly items = this._items.asReadonly();

  private readonly history = new MoodboardHistory();
  readonly canUndo = computed(() => {
    const last = this.history.last();
    if (last?.kind !== 'added') return !!last;
    // One still being sent cannot be deleted yet.
    return !this.items().some(({ id, key }) => id === null && last.keys.includes(key));
  });

  private readonly creations = new Subject<Creation>();
  private readonly changes = new Subject<Change>();
  private editionId = 0;
  private added = 0;

  /** How many changes of an item are still to be saved. */
  private readonly saving = new Map<number, number>();
  /** Something the others did could not be shown, or may have been missed. */
  private stale = false;
  /** Goes up with each change, from here or not: a list asked for before it is out of date. */
  private revision = 0;
  private refreshing?: Subscription;

  constructor() {
    // Both go on when the page is left: what was added or changed is still saved.
    this.creations
      .pipe(mergeMap((creation) => this.create(creation), REQUESTS_AT_ONCE))
      .subscribe();
    // One after the other: the last place of an item is the one that stays.
    this.changes.pipe(concatMap((change) => this.saveChange(change))).subscribe();
    const following = this.live.saved.subscribe((change) => this.showSaved(change));
    following.add(
      this.live.welcomed.subscribe(() => {
        this.stale = true;
        this.catchUp();
      }),
    );
    this.destroyRef.onDestroy(() => {
      following.unsubscribe();
      this.refreshing?.unsubscribe();
    });
  }

  // ── Loading ─────────────────────────────────────────────

  /** Empty until it is loaded. */
  open(editionId: number): void {
    this.editionId = editionId;
    this._items.set([]);
    this.state.reset();
    this.refreshing?.unsubscribe();
    this.stale = false;
  }

  load(loaded?: () => void): void {
    this.history.clear(); // what its steps start from may no longer be there
    const { revision } = this;
    this.state.run(this.client.get_moodboard(this.editionId), (items) => {
      // Those still being sent are not known by the server yet.
      const pending = this.items().filter(({ id }) => id === null);
      // The others keep their key, and so stay selected.
      const keys = new Map(this.items().map(({ id, key }) => [id, key]));
      this._items.set([...items.map((item) => toBoardItem(item, keys.get(item.id))), ...pending]);
      loaded?.();
      if (revision !== this.revision) this.stale = true;
      this.catchUp();
    });
  }

  // ── From the others ─────────────────────────────────────

  private showSaved(change: SavedChange): void {
    this.revision += 1;
    if (!this.state.loaded()) return; // see load()
    switch (change.type) {
      case 'added':
        for (const item of change.items) {
          const known = this.findById(item.id);
          const shown = toBoardItem(item, known?.key);
          if (known) this.replaceSaved(known, shown);
          else if (this.isBusy(item.id)) this.stale = true;
          else this._items.update((items) => [...items, shown]);
        }
        break;
      case 'moved':
        for (const { id, x, y, width, height } of change.items) {
          const frame = { x, y, width, height };
          this.updateSaved(id, (item) => ({ ...item, frame }));
        }
        break;
      case 'changed':
        this.updateSaved(change.id, (item) => {
          if (isRectangle(item)) return { ...item, color: change.color! };
          if (isText(item)) return { ...item, text: change.text!, size: change.text_size! };
          return item;
        });
        break;
      case 'deleted':
        for (const id of change.ids) {
          const known = this.findById(id);
          if (this.isBusy(id)) this.stale = true;
          else if (known) {
            this.hide(known.key);
            this.history.forget(known.key);
          }
        }
    }
    this.catchUp();
  }

  private findById(id: number): BoardItem | undefined {
    return this.items().find((item) => item.id === id);
  }

  private updateSaved(id: number, update: (item: BoardItem) => BoardItem): void {
    const known = this.findById(id);
    if (known) this.replaceSaved(known, update(known));
    else this.stale = true;
  }

  /** What was done to it here before can no longer be undone: it would undo their change too. */
  private replaceSaved(known: BoardItem, saved: BoardItem): void {
    if (this.isBusy(known.id!)) {
      this.stale = true;
      return;
    }
    this.replace([saved]);
    this.history.forget(known.key);
  }

  /** Being changed here: the one who does it must not see it move by itself. */
  private isBusy(id: number): boolean {
    return this.saving.has(id) || this.live.isHeldHere(id);
  }

  /** Once nothing is being changed here. */
  private catchUp(): void {
    if (!this.stale || !this.state.loaded() || this.isChanging()) return;
    const { editionId } = this;
    let revision = 0;
    this.refreshing?.unsubscribe();
    this.refreshing = timer(REFRESH_AFTER)
      .pipe(
        tap(() => (revision = this.revision)),
        switchMap(() => this.client.get_moodboard(editionId)),
      )
      .subscribe({
        next: (items) => {
          if (revision === this.revision && !this.isChanging()) {
            this.stale = false;
            this.merge(items);
          } else this.catchUp();
        },
        error: () => {}, // nobody asked for it; the next change tries again
      });
  }

  private isChanging(): boolean {
    return this.saving.size > 0 || this.live.isHolding();
  }

  /** Keeps the order, and what can be undone, of what is still the same. */
  private merge(saved: MoodboardItemResponse[]): void {
    const left = new Map(saved.map((item) => [item.id, item]));
    const kept = this.items().flatMap((item) => {
      if (item.id === null) return [item];
      const found = left.get(item.id);
      left.delete(item.id);
      const next = found && toBoardItem(found, item.key);
      if (next && sameContent(next, item) && sameFrame(next.frame, item.frame)) return [item];
      this.history.forget(item.key);
      return next ? [next] : [];
    });
    this._items.set([...kept, ...[...left.values()].map((item) => toBoardItem(item))]);
  }

  /** After what was changed is saved: until then, the others see it where it was moved. */
  release(hold: number): void {
    const request = defer(() => {
      this.live.release(hold);
      return EMPTY;
    });
    this.enqueue({ editionId: this.editionId, ids: [], request });
  }

  find(key: string): BoardItem | undefined {
    return this.items().find((item) => item.key === key);
  }

  // ── Only on screen ──────────────────────────────────────

  newKey(): string {
    return `new-${++this.added}`;
  }

  /** Nothing is sent: see `send()`. */
  show(item: BoardItem): void {
    this._items.update((items) => [...items, item]);
  }

  hide(key: string): void {
    this._items.update((items) => items.filter((item) => item.key !== key));
  }

  /** Nothing is saved: see `commit()`. */
  replace(changed: BoardItem[]): void {
    const byKey = new Map(changed.map((item) => [item.key, item]));
    this._items.update((items) => items.map((item) => byKey.get(item.key) ?? item));
  }

  /** In front of the others of their kind, until the page is loaded again. */
  raise(keys: string[]): void {
    this._items.update((items) => [
      ...items.filter(({ key }) => !keys.includes(key)),
      ...items.filter(({ key }) => keys.includes(key)),
    ]);
  }

  // ── Adding ──────────────────────────────────────────────

  /** A rectangle or a text that is already shown. */
  send(item: BoardRectangle | BoardText): void {
    this.history.remember({ kind: 'added', keys: [item.key] });
    const { editionId } = this;
    const frame = new FrameRequest(item.frame);
    const request = isRectangle(item)
      ? this.client.add_moodboard_rectangle(
          editionId,
          new NewMoodboardRectangleRequest({ frame, color: item.color }),
        )
      : this.client.add_moodboard_text(
          editionId,
          new NewMoodboardTextRequest({ frame, text: item.text, text_size: item.size }),
        );
    this.creations.next({ editionId, item, request });
  }

  /** Shown at once, then sent. `frames`: where each of them goes. */
  addImages(images: ReadImage[], frames: Frame[]): void {
    if (!images.length) return;
    const { editionId } = this;
    const creations = images.map(({ file, name }, index): Creation => {
      const local = URL.createObjectURL(file);
      const item: BoardImage = {
        key: this.newKey(),
        id: null,
        kind: MoodboardItemKind.Image,
        frame: frames[index],
        small: local,
        large: local,
      };
      const { x, y, width, height } = item.frame;
      const request = this.client
        .add_moodboard_image(editionId, { data: file, fileName: name }, x, y, width, height)
        .pipe(finalize(() => URL.revokeObjectURL(local)));
      return { editionId, item, request, name };
    });
    this._items.update((items) => [...items, ...creations.map(({ item }) => item)]);
    this.history.remember({ kind: 'added', keys: creations.map(({ item }) => item.key) });
    creations.forEach((creation) => this.creations.next(creation));
  }

  private create({ editionId, item, request, name }: Creation): Observable<unknown> {
    return request.pipe(
      tap((answer) => {
        this.revision += 1;
        const saved = toBoardItem(answer, item.key);
        const current = this.find(item.key);
        this._items.update((items) =>
          items
            // The list may have been loaded again before the answer: it is already in it.
            .filter(({ id }) => id !== saved.id)
            .map((other) => {
              if (other.key !== item.key) return other;
              return isImage(saved) ? { ...saved, frame: other.frame } : { ...other, id: saved.id };
            }),
        );
        if (!current) return;
        // Changed while it was being sent.
        this.save([{ before: item, after: { ...current, id: saved.id } }], editionId);
      }),
      catchError((error) => {
        this.hide(item.key);
        this.history.forget(item.key);
        this.messages.error(error, name ? { detail: name } : undefined);
        return EMPTY;
      }),
    );
  }

  // ── Changing ────────────────────────────────────────────

  /** Saves what really changed, as one step to undo. It is already shown: see `replace()`. */
  commit(edits: Edit[]): void {
    const changed = edits.filter(
      ({ before, after }) => !sameContent(after, before) || !sameFrame(after.frame, before.frame),
    );
    if (!changed.length) return;
    this.history.remember({ kind: 'changed', items: changed.map(({ before }) => before) });
    this.save(changed);
  }

  private save(edits: Edit[], editionId = this.editionId): void {
    for (const { before, after } of edits) {
      if (!sameContent(after, before)) this.saveContent(after, editionId);
    }
    const moved = edits.filter(({ before, after }) => !sameFrame(after.frame, before.frame));
    this.saveFrames(
      moved.map(({ after }) => after),
      editionId,
    );
  }

  /** One still being sent is changed once it is saved. */
  private saveContent(item: BoardItem, editionId: number): void {
    if (item.id === null || isImage(item)) return;
    const request = isRectangle(item)
      ? this.client.save_moodboard_color(item.id, new MoodboardColorRequest({ color: item.color }))
      : this.client.save_moodboard_text(
          item.id,
          new MoodboardTextRequest({ text: item.text, text_size: item.size }),
        );
    this.enqueue({ editionId, ids: [item.id], request });
  }

  private saveFrames(moved: BoardItem[], editionId: number): void {
    const items = moved.flatMap(({ id, frame }) =>
      id === null ? [] : [new MoodboardFrameRequest({ id, ...frame })],
    );
    if (!items.length) return;
    const request = this.client.move_moodboard_items(
      editionId,
      new MoodboardFramesRequest({ items }),
    );
    this.enqueue({ editionId, ids: items.map(({ id }) => id), request });
  }

  private enqueue(change: Change): void {
    this.revision += 1;
    for (const id of change.ids) this.saving.set(id, (this.saving.get(id) ?? 0) + 1);
    this.changes.next(change);
  }

  private saveChange({ editionId, ids, request }: Change): Observable<void> {
    return request.pipe(
      catchError((error) => {
        this.messages.error(error);
        // Someone else may have deleted one of them.
        if (!this.destroyRef.destroyed && editionId === this.editionId) this.load();
        return EMPTY;
      }),
      finalize(() => {
        for (const id of ids) {
          const left = this.saving.get(id)! - 1;
          if (left) this.saving.set(id, left);
          else this.saving.delete(id);
        }
        if (!this.destroyRef.destroyed) this.catchUp();
      }),
    );
  }

  // ── Deleting ────────────────────────────────────────────

  /** Only what is already saved. */
  delete(items: BoardItem[]): void {
    this.history.remember({ kind: 'deleted', items });
    this.markDeleted(items);
  }

  private markDeleted(items: BoardItem[]): void {
    const keys = items.map(({ key }) => key);
    this._items.update((all) => all.filter(({ key }) => !keys.includes(key)));
    const { editionId } = this;
    const ids = items.map(({ id }) => id!);
    const body = new MoodboardItemsRequest({ ids });
    this.enqueue({
      editionId,
      ids,
      request: this.client.mark_moodboard_items_deleted(editionId, body),
    });
  }

  private restore(items: BoardItem[]): void {
    this._items.update((all) => [...all, ...items]);
    const { editionId } = this;
    const ids = items.map(({ id }) => id!);
    const body = new MoodboardItemsRequest({ ids });
    this.enqueue({ editionId, ids, request: this.client.restore_moodboard_items(editionId, body) });
  }

  // ── Undoing ─────────────────────────────────────────────

  /** Who holds all that the last step changed: it cannot be undone yet. */
  undoHeldBy(): Participant | undefined {
    const step = this.history.last();
    if (!step || step.kind === 'deleted') return undefined;
    const keys = step.kind === 'added' ? step.keys : step.items.map(({ key }) => key);
    const holders = keys.flatMap((key) => {
      const item = this.find(key);
      return item ? [this.live.holder(item)?.participant] : [];
    });
    return holders.every((holder) => holder) ? holders[0] : undefined;
  }

  /** Takes the last step back, except on what someone else holds. Answers with the keys of what was deleted and is there again. */
  undo(): string[] {
    const step = this.history.last();
    if (!step || !this.canUndo()) return [];
    this.history.removeLast();
    switch (step.kind) {
      case 'added':
        this.markDeleted(
          this.items().filter((item) => step.keys.includes(item.key) && !this.live.holder(item)),
        );
        return [];
      case 'deleted':
        this.restore(step.items);
        return step.items.map(({ key }) => key);
      case 'changed':
        this.putBack(step.items);
        return [];
    }
  }

  private putBack(items: BoardItem[]): void {
    const edits = items.flatMap((old): Edit[] => {
      const before = this.find(old.key);
      if (!before || this.live.holder(before)) return [];
      // An image has its real addresses since it was sent.
      const after = isImage(before) ? { ...before, frame: old.frame } : { ...old, id: before.id };
      return [{ before, after }];
    });
    this.replace(edits.map(({ after }) => after));
    this.save(edits);
  }
}
