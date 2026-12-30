import { computed, DestroyRef, inject, Injectable, signal } from '@angular/core';
import { catchError, concatMap, EMPTY, finalize, mergeMap, Observable, Subject, tap } from 'rxjs';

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
  request: Observable<void>;
}

const REQUESTS_AT_ONCE = 3;

function sameContent(a: BoardItem, b: BoardItem): boolean {
  if (isRectangle(a)) return isRectangle(b) && a.color === b.color;
  if (isText(a)) return isText(b) && a.text === b.text && a.size === b.size;
  return true; // an image never changes
}

/** The items of a moodboard: shows each change at once, saves it, and can undo it. Provided by the widget, which
 * handles the canvas and the selection. */
@Injectable()
export class MoodboardStore {
  private readonly client = inject(MoodboardClient);
  private readonly messages = inject(Messages);
  private readonly destroyRef = inject(DestroyRef);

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

  constructor() {
    // Both go on when the page is left: what was added or changed is still saved.
    this.creations
      .pipe(mergeMap((creation) => this.create(creation), REQUESTS_AT_ONCE))
      .subscribe();
    // One after the other: the last place of an item is the one that stays.
    this.changes.pipe(concatMap((change) => this.saveChange(change))).subscribe();
  }

  // ── Loading ─────────────────────────────────────────────

  /** Empty until it is loaded. */
  open(editionId: number): void {
    this.editionId = editionId;
    this._items.set([]);
    this.state.reset();
  }

  load(loaded?: () => void): void {
    this.history.clear(); // what its steps start from may no longer be there
    this.state.run(this.client.get_moodboard(this.editionId), (items) => {
      // Those still being sent are not known by the server yet.
      const pending = this.items().filter(({ id }) => id === null);
      // The others keep their key, and so stay selected.
      const keys = new Map(this.items().map(({ id, key }) => [id, key]));
      this._items.set([...items.map((item) => toBoardItem(item, keys.get(item.id))), ...pending]);
      loaded?.();
    });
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
    this.changes.next({ editionId, request });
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
    this.changes.next({ editionId, request });
  }

  private saveChange({ editionId, request }: Change): Observable<void> {
    return request.pipe(
      catchError((error) => {
        this.messages.error(error);
        // Someone else may have deleted one of them.
        if (!this.destroyRef.destroyed && editionId === this.editionId) this.load();
        return EMPTY;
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
    const body = new MoodboardItemsRequest({ ids: items.map(({ id }) => id!) });
    this.changes.next({
      editionId,
      request: this.client.mark_moodboard_items_deleted(editionId, body),
    });
  }

  private restore(items: BoardItem[]): void {
    this._items.update((all) => [...all, ...items]);
    const { editionId } = this;
    const body = new MoodboardItemsRequest({ ids: items.map(({ id }) => id!) });
    this.changes.next({ editionId, request: this.client.restore_moodboard_items(editionId, body) });
  }

  // ── Undoing ─────────────────────────────────────────────

  /** Takes the last step back. Answers with the keys of what was deleted and is there again. */
  undo(): string[] {
    const step = this.history.last();
    if (!step || !this.canUndo()) return [];
    this.history.removeLast();
    switch (step.kind) {
      case 'added':
        this.markDeleted(this.items().filter(({ key }) => step.keys.includes(key)));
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
      if (!before) return [];
      // An image has its real addresses since it was sent.
      const after = isImage(before) ? { ...before, frame: old.frame } : { ...old, id: before.id };
      return [{ before, after }];
    });
    this.replace(edits.map(({ after }) => after));
    this.save(edits);
  }
}
