import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { NEVER, of, Subject } from 'rxjs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  IMoodboardItemResponse,
  MoodboardClient,
  MoodboardItemKind,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { MoodboardLive } from './moodboard-live';
import { Hold, previewed, SavedChange, withHold, withoutPreviewOf } from './moodboard-live-model';
import { BoardItem, BoardRectangle, toBoardItem } from './moodboard-model';
import { MoodboardStore } from './moodboard.store';

const FRAME = { x: 0, y: 0, width: 100, height: 100 };

function rectangle(id: number, change: Partial<IMoodboardItemResponse> = {}) {
  return { id, ...FRAME, kind: MoodboardItemKind.Rectangle, color: '#111111', ...change };
}

describe('MoodboardStore, with others', () => {
  const saved = new Subject<SavedChange>();
  const welcomed = new Subject<void>();
  const ana = { id: 1, name: 'Ana', color: 0 };
  let onServer: IMoodboardItemResponse[];
  let heldHere: number[];
  let heldByAna: number[];
  let store: MoodboardStore;
  const client = {
    get_moodboard: vi.fn(() => of(onServer)),
    move_moodboard_items: vi.fn(),
    save_moodboard_color: vi.fn(),
    mark_moodboard_items_deleted: vi.fn(),
  };

  const x = (id: number) => store.items().find((item) => item.id === id)?.frame.x;
  const ids = () => store.items().map(({ id }) => id);
  const moved = (id: number, to: number): SavedChange => ({
    type: 'moved',
    items: [{ id, ...FRAME, x: to }],
  });
  /** As the widget does. */
  const move = (id: number, to: number) => {
    const before = store.items().find((item) => item.id === id)!;
    const after = { ...before, frame: { ...before.frame, x: to } };
    store.replace([after]);
    store.commit([{ before, after }]);
  };

  beforeEach(() => {
    vi.useFakeTimers();
    vi.clearAllMocks();
    onServer = [rectangle(1), rectangle(2)];
    heldHere = [];
    heldByAna = [];
    for (const save of [
      client.move_moodboard_items,
      client.save_moodboard_color,
      client.mark_moodboard_items_deleted,
    ]) {
      save.mockImplementation(() => of(undefined));
    }
    const live = {
      saved,
      welcomed,
      holds: signal([]),
      isHeldHere: (id: number) => heldHere.includes(id),
      isHolding: () => heldHere.length > 0,
      holder: ({ id }: BoardItem) => (heldByAna.includes(id!) ? { participant: ana } : undefined),
      release: () => (heldHere = []),
    };
    TestBed.configureTestingModule({
      providers: [
        MoodboardStore,
        { provide: MoodboardClient, useValue: client },
        { provide: MoodboardLive, useValue: live },
        { provide: Messages, useValue: { error: vi.fn() } },
      ],
    });
    store = TestBed.inject(MoodboardStore);
    store.open(7);
    store.load();
  });

  afterEach(() => {
    TestBed.resetTestingModule();
    vi.useRealTimers();
  });

  it('shows what they add, move, change and delete', () => {
    saved.next({ type: 'added', items: [rectangle(3)] });
    saved.next(moved(1, 50));
    saved.next({ type: 'changed', id: 1, color: '#222222', text: null, text_size: null });
    saved.next({ type: 'deleted', ids: [2] });
    expect(ids()).toEqual([1, 3]);
    expect(x(1)).toBe(50);
    expect((store.items()[0] as BoardRectangle).color).toBe('#222222');
    vi.runAllTimers();
    expect(client.get_moodboard).toHaveBeenCalledTimes(1); // nothing was missed
  });

  it('can still undo what they did not touch, and only that', () => {
    move(1, 10);
    move(2, 20);
    saved.next(moved(2, 99));
    store.undo();
    expect([x(1), x(2)]).toEqual([0, 99]);
    expect(store.canUndo()).toBe(false);
  });

  it('does not undo what someone holds', () => {
    move(1, 10);
    heldByAna = [1];
    expect(store.undoHeldBy()).toBe(ana);
    heldByAna = [];
    expect(store.undoHeldBy()).toBeUndefined();
  });

  it('leaves alone what is held here, then catches up', () => {
    heldHere = [1];
    onServer = [rectangle(1, { x: 50 }), rectangle(2)];
    saved.next(moved(1, 50));
    vi.runAllTimers();
    expect(x(1)).toBe(0);
    store.release(1);
    vi.runAllTimers();
    expect(x(1)).toBe(50);
  });

  it('leaves alone what is still being saved, then catches up', () => {
    const answer = new Subject<void>();
    client.move_moodboard_items.mockImplementation(() => answer);
    move(1, 10);
    saved.next(moved(1, 50));
    expect(x(1)).toBe(10);
    onServer = [rectangle(1, { x: 10 }), rectangle(2, { x: 5 })];
    answer.complete();
    vi.runAllTimers();
    expect([x(1), x(2)]).toEqual([10, 5]);
  });

  it('catches up after a lost connection, and keeps what can be undone', () => {
    move(1, 10);
    const { key } = store.items()[0];
    onServer = [rectangle(1, { x: 10 }), rectangle(3)];
    welcomed.next();
    vi.runAllTimers();
    expect(ids()).toEqual([1, 3]);
    expect(store.items()[0].key).toBe(key);
    store.undo();
    expect(x(1)).toBe(0);
  });

  it('does not show a list that is already out of date', () => {
    const late = new Subject<IMoodboardItemResponse[]>();
    client.get_moodboard.mockImplementationOnce(() => late as never);
    welcomed.next();
    vi.advanceTimersByTime(300);
    saved.next(moved(1, 50));
    late.next([rectangle(1), rectangle(2)]);
    expect(x(1)).toBe(50);
    onServer = [rectangle(1, { x: 50 }), rectangle(2)];
    vi.runAllTimers();
    expect(x(1)).toBe(50);
  });

  it('does not wait for ever for an answer that does not come', () => {
    client.get_moodboard.mockImplementationOnce(() => NEVER as never);
    welcomed.next();
    vi.runAllTimers();
    saved.next(moved(1, 50));
    expect(x(1)).toBe(50);
  });
});

describe('What the others hold', () => {
  const item = toBoardItem(rectangle(1));
  const first: Hold = { participant: 1, hold: 1, ids: [1], preview: { by: { x: 50, y: 0 } } };
  const second: Hold = { ...first, hold: 2, preview: { by: { x: 5, y: 0 } } };
  const shownAt = (holds: Hold[], from = item) => previewed([from], holds)[0].frame.x;

  it('is shown where they are moving it', () => {
    expect(shownAt([first])).toBe(50);
    expect(shownAt([{ ...first, ids: [2] }])).toBe(0);
    const frame = { ...FRAME, x: 7 };
    expect(shownAt([{ ...first, preview: { frame } }])).toBe(7);
  });

  it('does not jump when it is saved while they move it again', () => {
    expect(shownAt([first, second])).toBe(55);
    const there = { ...item, frame: { ...FRAME, x: 50 } };
    expect(shownAt(withoutPreviewOf([first, second], [1]), there)).toBe(55);
  });

  it('stays where it is when they say again that they hold it', () => {
    expect(withHold([first], { participant: 1, hold: 1, ids: [1] })).toEqual([first]);
  });
});
