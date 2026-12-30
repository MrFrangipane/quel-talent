import { A11yModule } from '@angular/cdk/a11y';
import { DOCUMENT } from '@angular/common';
import {
  afterNextRender,
  Component,
  computed,
  DestroyRef,
  effect,
  ElementRef,
  inject,
  Injector,
  input,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { TooltipModule } from 'primeng/tooltip';
import { catchError, concatMap, EMPTY, finalize, mergeMap, Observable, Subject, tap } from 'rxjs';

import {
  EditionResponse,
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
  Permission,
  TextSize,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { LayoutService } from '../../core/layout.service';
import { Messages } from '../../core/messages.service';
import { BackEntry } from '../../core/utils/back-entry';
import { LoadState } from '../../core/utils/load-state';
import { LoadStateComponent } from '../../shared/components/load-state.component';
import { PanZoomDirective, Point } from '../../shared/directives/pan-zoom.directive';
import {
  BoardImage,
  BoardItem,
  BoardRectangle,
  BoardText,
  bounds,
  boxed,
  boxFrom,
  COLORS,
  FONT_SIZES,
  Frame,
  Handle,
  imageFiles,
  imageUrl,
  isImage,
  isRectangle,
  isText,
  MIN_SIDE,
  movedWith,
  newFrames,
  readableSize,
  readImage,
  resized,
  scaled,
  sameFrame,
  stacked,
  TEXT_SIZES,
  toBoardItem,
} from './moodboard-model';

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

const LEFT_AND_RIGHT: Handle[] = [
  { x: -1, y: 0 },
  { x: 1, y: 0 },
];
/** The corners last, above the sides. */
const ALL_AROUND: Handle[] = [
  ...LEFT_AND_RIGHT,
  { x: 0, y: -1 },
  { x: 0, y: 1 },
  { x: -1, y: -1 },
  { x: 1, y: -1 },
  { x: -1, y: 1 },
  { x: 1, y: 1 },
];
const HANDLES: Record<MoodboardItemKind, Handle[]> = {
  [MoodboardItemKind.Image]: ALL_AROUND,
  [MoodboardItemKind.Rectangle]: ALL_AROUND,
  [MoodboardItemKind.Text]: LEFT_AND_RIGHT, // its height follows from its words
};
/** On screen, in pixels: the handles of a smaller item would cover it, and it could no longer be moved. */
const MIN_RESIZABLE = 48;

/** What « Annuler » takes back. */
type Step =
  | { readonly kind: 'added'; readonly keys: string[] }
  | { readonly kind: 'deleted'; readonly items: BoardItem[] }
  /** Moved, resized, written or coloured: as they were before. */
  | { readonly kind: 'changed'; readonly items: BoardItem[] };

interface Edit {
  readonly before: BoardItem;
  readonly after: BoardItem;
}

const MAX_STEPS = 100;

/** Where the keys and the pasting are not for the canvas. */
const ELSEWHERE = 'input, textarea, [contenteditable], .p-dialog';

function isElsewhere(event: Event): boolean {
  return !!(event.target as HTMLElement | null)?.closest?.(ELSEWHERE);
}

function toggled(keys: string[], key: string): string[] {
  return keys.includes(key) ? keys.filter((other) => other !== key) : [...keys, key];
}

function sameContent(a: BoardItem, b: BoardItem): boolean {
  if (isRectangle(a)) return isRectangle(b) && a.color === b.color;
  if (isText(a)) return isText(b) && a.text === b.text && a.size === b.size;
  return true; // an image never changes
}

function shared<T>(values: T[]): T | null {
  return values.length && values.every((value) => value === values[0]) ? values[0] : null;
}

function around(center: Point, size: { width: number; height: number }): Frame {
  const { width, height } = size;
  return {
    x: Math.round(center.x - width / 2),
    y: Math.round(center.y - height / 2),
    width,
    height,
  };
}

/** The moodboard of an edition: images, rectangles and texts on a canvas without limits. Every member looks at
 * it; organizers and the communication role change it, but not on a phone. Each change is saved at once.
 * It can cover the whole page: the same component, so nothing being done is lost. */
@Component({
  selector: 'app-moodboard-widget',
  imports: [A11yModule, PanZoomDirective, ButtonModule, TooltipModule, LoadStateComponent],
  templateUrl: './moodboard-widget.component.html',
  styleUrl: './moodboard-widget.component.scss',
  host: {
    '(document:paste)': 'paste($event)',
    '(document:keydown.control.z)': 'onUndoKey($event)',
    '(document:keydown.meta.z)': 'onUndoKey($event)',
    '(document:keydown.escape)': 'onEscape($event)',
  },
})
export class MoodboardWidgetComponent {
  private readonly client = inject(MoodboardClient);
  private readonly messages = inject(Messages);
  private readonly destroyRef = inject(DestroyRef);
  private readonly injector = inject(Injector);

  readonly edition = input.required<EditionResponse>();
  private readonly editionId = computed(() => this.edition().id);
  private readonly phone = inject(LayoutService).isMobile;
  readonly isManager = inject(AuthService).can(Permission.Manage_moodboard);
  readonly canManage = computed(() => this.isManager && !this.phone());

  readonly state = new LoadState();
  readonly items = signal<BoardItem[]>([]);
  readonly shown = computed(() => stacked(this.items()));
  readonly percent = computed(() => Math.round((this.panZoom()?.view().scale ?? 1) * 100));

  readonly selected = signal<string[]>([]);
  private readonly selection = computed(() =>
    this.items().filter(({ key }) => this.selected().includes(key)),
  );
  /** One at a time. */
  readonly resizable = computed(() => (this.selected().length === 1 ? this.selected()[0] : null));
  readonly deletable = computed(() => this.selection().filter(({ id }) => id !== null));
  readonly selectedRectangles = computed(() => this.selection().filter(isRectangle));
  readonly selectedTexts = computed(() => this.selection().filter(isText));
  /** Those the selected ones share. */
  readonly color = computed(() => shared(this.selectedRectangles().map(({ color }) => color)));
  readonly textSize = computed(() => shared(this.selectedTexts().map(({ size }) => size)));
  readonly colors = COLORS;
  readonly textSizes = TEXT_SIZES;
  readonly fontSizes = FONT_SIZES;
  readonly handles = HANDLES;
  readonly Kind = MoodboardItemKind;

  /** Being dragged, with what the rectangles among them carry. */
  readonly dragged = signal<ReadonlySet<string>>(new Set());
  /** The text being written, and its words so far. */
  readonly editing = signal<string | null>(null);
  readonly draft = signal('');
  /** Being drawn, to select what is in it. */
  readonly box = signal<Frame | null>(null);
  private readonly steps = signal<Step[]>([]);
  readonly canUndo = computed(() => {
    const last = this.steps().at(-1);
    if (last?.kind !== 'added') return !!last;
    // One still being sent cannot be deleted yet.
    return !this.items().some(({ id, key }) => id === null && last.keys.includes(key));
  });
  readonly dropping = signal(false);
  /** Over the whole page. */
  readonly expanded = signal(false);
  private readonly backEntry = new BackEntry(() => {
    this.backEntry.forget();
    this.expanded.set(false);
  });

  private readonly board = viewChild<ElementRef<HTMLElement>>('board');
  private readonly canvas = viewChild<ElementRef<HTMLElement>>('canvas');
  readonly panZoom = viewChild(PanZoomDirective);
  private readonly editor = viewChild<ElementRef<HTMLTextAreaElement>>('editor');

  private readonly creations = new Subject<Creation>();
  private readonly changes = new Subject<Change>();
  /** Where the mouse is over the canvas: a pasted image goes there. */
  private pointer: Point | null = null;
  /** How far the items being dragged are from their place. */
  private offset: Point = { x: 0, y: 0 };
  private fitted = false;
  private added = 0;

  constructor() {
    const page = inject(DOCUMENT).documentElement;
    effect((onCleanup) => {
      if (!this.expanded()) return;
      page.classList.add('app-page-covered');
      onCleanup(() => page.classList.remove('app-page-covered')); // also when the page is left
    });
    this.destroyRef.onDestroy(() => this.backEntry.forget());
    effect(() => {
      this.editionId();
      untracked(() => {
        this.items.set([]);
        this.selected.set([]);
        this.editing.set(null);
        this.pointer = null;
        this.fitted = false;
        this.collapse();
        this.dragged.set(new Set());
        this.box.set(null);
        this.state.reset();
        this.load();
      });
    });
    effect(() => {
      const editor = this.editor()?.nativeElement;
      editor?.focus({ preventScroll: true });
      editor?.setSelectionRange(editor.value.length, editor.value.length);
    });
    // A tablet that is turned, or a window that gets narrow.
    effect(() => {
      if (this.canManage()) return;
      untracked(() => {
        this.stopEditing();
        this.selected.set([]);
      });
    });
    // Both go on when the page is left: what was added or changed is still saved.
    this.creations
      .pipe(mergeMap((creation) => this.create(creation), REQUESTS_AT_ONCE))
      .subscribe();
    // One after the other: the last place of an item is the one that stays.
    this.changes.pipe(concatMap((change) => this.saveChange(change))).subscribe();
  }

  load(): void {
    this.steps.set([]); // what they start from may no longer be there
    this.state.run(this.client.get_moodboard(this.editionId()), (items) => {
      // Those still being sent are not known by the server yet.
      const pending = this.items().filter(({ id }) => id === null);
      // The others keep their key, and so stay selected.
      const keys = new Map(this.items().map(({ id, key }) => [id, key]));
      this.items.set([...items.map((item) => toBoardItem(item, keys.get(item.id))), ...pending]);
      if (this.fitted) return; // later, the view is where the user left it
      this.fitted = true;
      afterNextRender(() => this.showAll(false), { injector: this.injector });
    });
  }

  url(image: BoardImage): string {
    const view = this.panZoom()?.view();
    return view ? imageUrl(image, view) : image.small;
  }

  // ── View ────────────────────────────────────────────────

  showAll(animated = true): void {
    if (this.items().length) this.panZoom()?.fit(bounds(this.items()), { animated });
  }

  expand(): void {
    this.expanded.set(true);
    if (this.phone()) this.backEntry.add();
  }

  collapse(): void {
    this.expanded.set(false);
    this.backEntry.remove();
  }

  /** A text being written keeps this key for itself. */
  onEscape(event: Event): void {
    if (!this.expanded() || isElsewhere(event) || this.panZoom()?.isHeld()) return;
    this.collapse();
  }

  onPointer(event: PointerEvent): void {
    this.pointer = { x: event.clientX, y: event.clientY };
  }

  onPointerLeave(): void {
    this.pointer = null;
  }

  /** So that the keys reach the canvas. A text being written loses the focus: it is saved. */
  focusBoard(): void {
    this.board()?.nativeElement.focus({ preventScroll: true });
  }

  // ── Selecting, moving and resizing ──────────────────────

  /** With Shift, from anywhere: a box that adds what is in it to the selection. */
  startBox(event: PointerEvent): void {
    const target = event.target as Element;
    if (!this.canManage() || event.button !== 0 || !event.shiftKey) return;
    if (target.closest('.handle')) return;
    const panZoom = this.panZoom()!;
    const from = panZoom.toContent({ x: event.clientX, y: event.clientY });
    const before = this.selected();
    const key = target.closest<HTMLElement>('[data-key]')?.dataset['key'];
    panZoom.follow(event, {
      move: (dx, dy) => {
        const box = boxFrom(from, dx, dy);
        this.box.set(box);
        this.selected.set([...new Set([...before, ...boxed(box, this.items())])]);
      },
      end: (moved) => {
        this.box.set(null);
        if (!moved && key) this.selected.set(toggled(before, key));
      },
      cancel: () => {
        this.box.set(null);
        this.selected.set(before);
      },
    });
  }

  /** A click alone selects one item, or takes it in or out of the selection with Ctrl. */
  startMove(event: PointerEvent, { key }: BoardItem): void {
    // A handle is inside its item, and resizes it.
    if (event.button !== 0 || (event.target as Element).closest('.handle')) return;
    if (event.shiftKey) return; // see startBox()
    this.focusBoard();
    const adding = event.ctrlKey || event.metaKey;
    const before = this.selected();
    const known = before.includes(key);
    if (!known) this.selected.set(adding ? toggled(before, key) : [key]);

    const style = this.canvas()?.nativeElement.style;
    this.panZoom()?.follow(event, {
      move: (dx, dy) => {
        // Straight to the page: hundreds of items may move.
        style?.setProperty('--dx', `${dx}px`);
        style?.setProperty('--dy', `${dy}px`);
        if (!this.dragged().size) this.dragged.set(movedWith(this.selected(), this.items()));
        this.offset = { x: dx, y: dy };
      },
      end: (moved) => {
        if (moved) this.moveDragged();
        else if (known) this.selected.set(adding ? toggled(before, key) : [key]);
        this.raise();
      },
      cancel: () => this.dragged.set(new Set()),
    });
  }

  /** Where they were dropped is where they are. */
  private moveDragged(): void {
    const dragged = this.dragged();
    const { x, y } = this.offset;
    this.dragged.set(new Set());
    const edits = this.items()
      .filter(({ key }) => dragged.has(key))
      .map((before): Edit => {
        const { frame } = before;
        const moved = { ...frame, x: Math.round(frame.x + x), y: Math.round(frame.y + y) };
        return { before, after: { ...before, frame: moved } };
      });
    this.replace(edits.map(({ after }) => after));
    this.commit(edits);
  }

  /** The images just used come in front of the others, until the page is loaded again. */
  private raise(): void {
    const selected = this.selected();
    const isUsed = (item: BoardItem) => isImage(item) && selected.includes(item.key);
    if (!this.items().some(isUsed)) return;
    this.items.update((items) => [
      ...items.filter((item) => !isUsed(item)),
      ...items.filter(isUsed),
    ]);
  }

  isResizable({ frame }: BoardItem): boolean {
    const scale = this.panZoom()?.view().scale ?? 1;
    return Math.max(frame.width, frame.height) * scale >= MIN_RESIZABLE;
  }

  /** What is on a rectangle stays in place. */
  startResize(event: PointerEvent, { key }: BoardItem, handle: Handle): void {
    if (event.button !== 0) return;
    this.focusBoard(); // first: it may save the words of a text
    const before = this.find(key);
    if (!before) return;
    const show = (frame: Frame) => {
      const item = this.find(key);
      if (item) this.replace([{ ...item, frame }]);
    };
    const resize = isImage(before) ? scaled : resized;
    this.panZoom()?.follow(event, {
      move: (dx, dy) => show(resize(before.frame, handle, dx, dy)),
      end: () => {
        const item = this.find(key);
        if (item) this.change([{ before, after: item }]);
      },
      cancel: () => show(before.frame),
    });
  }

  private find(key: string): BoardItem | undefined {
    return this.items().find((item) => item.key === key);
  }

  // ── Adding ──────────────────────────────────────────────

  addRectangle(): void {
    const panZoom = this.panZoom();
    if (!panZoom) return;
    const { area } = panZoom.view();
    const size = { width: Math.round(area.width / 2), height: Math.round(area.height / 2) };
    const rectangle: BoardRectangle = {
      key: this.newKey(),
      id: null,
      kind: MoodboardItemKind.Rectangle,
      frame: around(panZoom.center(), size),
      color: COLORS[0].value,
    };
    this.items.update((items) => [...items, rectangle]);
    this.selected.set([rectangle.key]);
    this.remember({ kind: 'added', keys: [rectangle.key] });
    this.sendShape(rectangle);
  }

  /** Sent once it has words. */
  addText(): void {
    const panZoom = this.panZoom();
    if (!panZoom) return;
    const size = readableSize(panZoom.view().scale);
    const font = FONT_SIZES[size];
    const text: BoardText = {
      key: this.newKey(),
      id: null,
      kind: MoodboardItemKind.Text,
      frame: around(panZoom.center(), { width: font * 12, height: Math.round(font * 1.5) }),
      text: '',
      size,
    };
    this.items.update((items) => [...items, text]);
    this.selected.set([text.key]);
    this.edit(text);
  }

  private newKey(): string {
    return `new-${++this.added}`;
  }

  private sendShape(item: BoardRectangle | BoardText): void {
    const editionId = this.editionId();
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

  paste(event: ClipboardEvent): void {
    if (!this.canManage() || !this.panZoom()) return;
    if (isElsewhere(event)) return;
    const files = imageFiles(event.clipboardData);
    if (files.length) {
      event.preventDefault();
      this.add(files, this.pointer);
    } else {
      this.messages.info(
        'Aucune image à coller',
        "Copiez une image, avec un clic droit puis « Copier l'image », ou une capture d'écran.",
      );
    }
  }

  dragOver(event: DragEvent): void {
    if (!this.canManage() || !event.dataTransfer?.types.includes('Files')) return;
    event.preventDefault();
    this.dropping.set(true);
  }

  drop(event: DragEvent): void {
    this.dropping.set(false);
    if (!this.canManage() || !event.dataTransfer?.types.includes('Files')) return;
    event.preventDefault(); // the browser would open the file instead of the app
    const files = imageFiles(event.dataTransfer);
    if (files.length) this.add(files, { x: event.clientX, y: event.clientY });
    else this.messages.warn('Seules les images peuvent être ajoutées au moodboard');
  }

  choose(field: HTMLInputElement): void {
    const files = [...(field.files ?? [])];
    field.value = ''; // the same file can be chosen again
    this.add(files, null);
  }

  /** Shown at once, then sent. Around a point of the screen, or in the middle of the view. */
  private async add(files: File[], at: Point | null): Promise<void> {
    const editionId = this.editionId();
    // Before reading the files: the view may move meanwhile.
    const panZoom = this.panZoom();
    const center = at ? panZoom?.toContent(at) : panZoom?.center();
    if (!files.length || !center) return;
    const read = await Promise.allSettled(files.map(readImage));
    read.forEach((result, index) => {
      if (result.status === 'rejected') {
        this.messages.error('Image illisible', { detail: files[index].name });
      }
    });
    const sources = read.flatMap((result) => (result.status === 'fulfilled' ? [result.value] : []));
    if (this.destroyRef.destroyed || editionId !== this.editionId()) return;
    const frames = newFrames(sources, center);
    const creations = sources.map(({ file, name }, index): Creation => {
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
    this.items.update((items) => [...items, ...creations.map(({ item }) => item)]);
    if (!creations.length) return;
    this.remember({ kind: 'added', keys: creations.map(({ item }) => item.key) });
    creations.forEach((creation) => this.creations.next(creation));
  }

  private create({ editionId, item, request, name }: Creation): Observable<unknown> {
    return request.pipe(
      tap((answer) => {
        const saved = toBoardItem(answer, item.key);
        const current = this.items().find(({ key }) => key === item.key);
        this.items.update((items) =>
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
        this.items.update((items) => items.filter(({ key }) => key !== item.key));
        this.forget(item.key);
        this.messages.error(error, name ? { detail: name } : undefined);
        return EMPTY;
      }),
    );
  }

  // ── Changing ────────────────────────────────────────────

  setColor(color: string): void {
    this.change(
      this.selectedRectangles().map((before) => ({ before, after: { ...before, color } })),
    );
  }

  /** The words stay on the same lines: the width follows. */
  setTextSize(size: TextSize): void {
    this.change(
      this.selectedTexts().map((before) => {
        const ratio = FONT_SIZES[size] / FONT_SIZES[before.size];
        const width = Math.max(MIN_SIDE, Math.round(before.frame.width * ratio));
        return { before, after: { ...before, size, frame: { ...before.frame, width } } };
      }),
    );
  }

  onEnter(event: Event): void {
    const [text, ...others] = this.selectedTexts();
    if (event.target !== event.currentTarget || !text || others.length) return;
    event.preventDefault(); // it would be the first character
    this.edit(text);
  }

  edit(text: BoardText): void {
    if (!this.canManage() || this.editing() === text.key) return;
    this.draft.set(text.text);
    this.editing.set(text.key);
  }

  /** When the field loses the focus. An empty text is not kept; one that was not empty stays as it was. */
  stopEditing(): void {
    const key = this.editing();
    this.editing.set(null);
    const item = key && this.find(key);
    if (!item || !isText(item)) return;
    const text = this.draft().trimEnd();
    if (text.trim()) {
      if (text !== item.text) this.change([{ before: item, after: { ...item, text } }]);
    } else if (!item.text) {
      this.items.update((items) => items.filter((other) => other !== item));
    }
  }

  /** Shown at once. The height of a text is only known once it is drawn: saved after that. */
  private change(edits: Edit[]): void {
    this.replace(edits.map(({ after }) => after));
    afterNextRender(
      () => {
        const measured = edits.map(({ before, after }) => ({
          before,
          after: isText(after) ? this.measured(after) : after,
        }));
        this.replace(measured.map(({ after }) => after));
        const [first] = measured;
        if (first && isText(first.before) && !first.before.text && isText(first.after)) {
          this.remember({ kind: 'added', keys: [first.after.key] });
          this.sendShape(first.after);
        } else {
          this.commit(measured);
        }
      },
      { injector: this.injector },
    );
  }

  /** Saves what really changed, as one step to undo. */
  private commit(edits: Edit[]): void {
    const changed = edits.filter(
      ({ before, after }) => !sameContent(after, before) || !sameFrame(after.frame, before.frame),
    );
    if (!changed.length) return;
    this.remember({ kind: 'changed', items: changed.map(({ before }) => before) });
    this.save(changed);
  }

  private save(edits: Edit[], editionId = this.editionId()): void {
    for (const { before, after } of edits) {
      if (!sameContent(after, before)) this.saveContent(after, editionId);
    }
    const moved = edits.filter(({ before, after }) => !sameFrame(after.frame, before.frame));
    this.saveFrames(
      moved.map(({ after }) => after),
      editionId,
    );
  }

  private replace(changed: BoardItem[]): void {
    const byKey = new Map(changed.map((item) => [item.key, item]));
    this.items.update((items) => items.map((item) => byKey.get(item.key) ?? item));
  }

  private measured(text: BoardText): BoardText {
    const element = this.board()?.nativeElement.querySelector<HTMLElement>(
      `[data-key="${text.key}"]`,
    );
    const height = Math.max(MIN_SIDE, element?.offsetHeight ?? text.frame.height);
    return { ...text, frame: { ...text.frame, height } };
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
        if (!this.destroyRef.destroyed && editionId === this.editionId()) this.load();
        return EMPTY;
      }),
    );
  }

  // ── Deleting ────────────────────────────────────────────

  /** Without a question, as it can be undone. What is on a rectangle stays. */
  deleteSelected(): void {
    const items = this.deletable();
    if (!items.length) return;
    this.messages.clear();
    this.remember({ kind: 'deleted', items });
    this.delete(items);
  }

  private delete(items: BoardItem[]): void {
    const keys = items.map(({ key }) => key);
    this.items.update((all) => all.filter(({ key }) => !keys.includes(key)));
    this.selected.update((all) => all.filter((key) => !keys.includes(key)));
    const editionId = this.editionId();
    const body = new MoodboardItemsRequest({ ids: items.map(({ id }) => id!) });
    this.changes.next({
      editionId,
      request: this.client.mark_moodboard_items_deleted(editionId, body),
    });
  }

  private restore(items: BoardItem[]): void {
    this.items.update((all) => [...all, ...items]);
    const editionId = this.editionId();
    const body = new MoodboardItemsRequest({ ids: items.map(({ id }) => id!) });
    this.changes.next({ editionId, request: this.client.restore_moodboard_items(editionId, body) });
  }

  // ── Undoing ─────────────────────────────────────────────

  onUndoKey(event: Event): void {
    if (!this.canManage() || isElsewhere(event)) return;
    event.preventDefault();
    this.undo();
  }

  /** Only what was done here, since the page was opened. */
  undo(): void {
    const step = this.steps().at(-1);
    if (!step || !this.canUndo() || this.dragged().size) return;
    this.messages.clear();
    this.steps.update((steps) => steps.slice(0, -1));
    switch (step.kind) {
      case 'added':
        this.delete(this.items().filter(({ key }) => step.keys.includes(key)));
        break;
      case 'deleted':
        this.restore(step.items);
        this.selected.set(step.items.map(({ key }) => key));
        break;
      case 'changed': {
        const edits = step.items.flatMap((old): Edit[] => {
          const before = this.find(old.key);
          if (!before) return [];
          // An image has its real addresses since it was sent.
          const after = isImage(before)
            ? { ...before, frame: old.frame }
            : { ...old, id: before.id };
          return [{ before, after }];
        });
        this.replace(edits.map(({ after }) => after));
        this.save(edits);
      }
    }
  }

  private remember(step: Step): void {
    this.steps.update((steps) => [...steps, step].slice(-MAX_STEPS));
  }

  /** It could not be added: nothing about it is left to undo. */
  private forget(key: string): void {
    this.steps.update((steps) =>
      steps
        .map((step) =>
          step.kind === 'added'
            ? { ...step, keys: step.keys.filter((other) => other !== key) }
            : { ...step, items: step.items.filter((item) => item.key !== key) },
        )
        .filter((step) => (step.kind === 'added' ? step.keys : step.items).length),
    );
  }
}
