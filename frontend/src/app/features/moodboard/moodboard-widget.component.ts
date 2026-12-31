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
  NgZone,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ButtonModule } from 'primeng/button';
import { TooltipModule } from 'primeng/tooltip';

import {
  EditionResponse,
  MoodboardItemKind,
  Permission,
  TextSize,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { LayoutService } from '../../core/layout.service';
import { Messages } from '../../core/messages.service';
import { BackEntry } from '../../core/utils/back-entry';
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
  stacked,
} from './moodboard-model';
import { MoodboardCursorsComponent } from './moodboard-cursors.component';
import { Holder, MoodboardLive } from './moodboard-live';
import { cursorColor, Participant, previewed } from './moodboard-live-model';
import { MoodboardPresenceComponent } from './moodboard-presence.component';
import { MoodboardToolsComponent } from './moodboard-tools.component';
import { MoodboardZoomComponent } from './moodboard-zoom.component';
import { Edit, MoodboardStore } from './moodboard.store';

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

/** Where the keys and the pasting are not for the canvas. */
const ELSEWHERE = 'input, textarea, [contenteditable], .p-dialog';

function isElsewhere(event: Event): boolean {
  return !!(event.target as HTMLElement | null)?.closest?.(ELSEWHERE);
}

function toggled(keys: string[], key: string): string[] {
  return keys.includes(key) ? keys.filter((other) => other !== key) : [...keys, key];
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
 * It can cover the whole page: the same component, so nothing being done is lost. What is on it, and saving it, is
 * in `MoodboardStore`; the others who have it open, in `MoodboardLive`. */
@Component({
  selector: 'app-moodboard-widget',
  imports: [
    A11yModule,
    PanZoomDirective,
    ButtonModule,
    TooltipModule,
    LoadStateComponent,
    MoodboardCursorsComponent,
    MoodboardPresenceComponent,
    MoodboardToolsComponent,
    MoodboardZoomComponent,
  ],
  templateUrl: './moodboard-widget.component.html',
  styleUrl: './moodboard-widget.component.scss',
  providers: [MoodboardLive, MoodboardStore],
  host: {
    '(document:paste)': 'paste($event)',
    '(document:keydown.control.z)': 'onUndoKey($event)',
    '(document:keydown.meta.z)': 'onUndoKey($event)',
    '(document:keydown.escape)': 'onEscape($event)',
  },
})
export class MoodboardWidgetComponent {
  private readonly store = inject(MoodboardStore);
  private readonly live = inject(MoodboardLive);
  private readonly messages = inject(Messages);
  private readonly destroyRef = inject(DestroyRef);
  private readonly injector = inject(Injector);

  readonly edition = input.required<EditionResponse>();
  private readonly editionId = computed(() => this.edition().id);
  private readonly phone = inject(LayoutService).isMobile;
  readonly isManager = inject(AuthService).can(Permission.Manage_moodboard);
  readonly canManage = computed(() => this.isManager && !this.phone());

  readonly state = this.store.state;
  readonly items = this.store.items;
  readonly canUndo = this.store.canUndo;
  readonly shown = computed(() => stacked(previewed(this.items(), this.live.holds())));
  readonly percent = computed(() => Math.round((this.panZoom()?.view().scale ?? 1) * 100));

  readonly selected = signal<string[]>([]);
  readonly selection = computed(() =>
    this.items().filter(({ key }) => this.selected().includes(key)),
  );
  /** One at a time. */
  readonly resizable = computed(() => (this.selected().length === 1 ? this.selected()[0] : null));
  readonly deletable = computed(() => this.free(this.selection()).filter(({ id }) => id !== null));
  readonly selectedRectangles = computed(() => this.selection().filter(isRectangle));
  readonly selectedTexts = computed(() => this.selection().filter(isText));
  /** Those the selected ones share. */
  readonly color = computed(() => shared(this.selectedRectangles().map(({ color }) => color)));
  readonly textSize = computed(() => shared(this.selectedTexts().map(({ size }) => size)));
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

  /** Where the mouse is over the canvas: a pasted image goes there. */
  private pointer: Point | null = null;
  /** How far the items being dragged are from their place. */
  private offset: Point = { x: 0, y: 0 };
  private fitted = false;
  /** What is being moved or resized, and the text being written, as the others know them. */
  private moving: number | null = null;
  private writing: number | null = null;

  constructor() {
    const page = inject(DOCUMENT).documentElement;
    effect((onCleanup) => {
      if (!this.expanded()) return;
      page.classList.add('app-page-covered');
      onCleanup(() => page.classList.remove('app-page-covered')); // also when the page is left
    });
    this.destroyRef.onDestroy(() => this.backEntry.forget());
    effect(() => {
      const editionId = this.editionId();
      untracked(() => {
        this.moving = null;
        this.writing = null;
        this.store.open(editionId);
        this.live.follow(editionId);
        this.selected.set([]);
        this.editing.set(null);
        this.pointer = null;
        this.fitted = false;
        this.collapse();
        this.dragged.set(new Set());
        this.box.set(null);
        this.load();
      });
    });
    const zone = inject(NgZone);
    this.live.refused
      .pipe(takeUntilDestroyed())
      .subscribe(({ hold, by }) => zone.run(() => this.onRefused(hold, by)));
    // Someone may have deleted it.
    effect(() => {
      const key = this.editing();
      if (key && !this.items().some((item) => item.key === key))
        untracked(() => this.stopEditing());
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
  }

  load(): void {
    this.store.load(() => {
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

  /** As large as the screen allows. */
  showSelected(): void {
    const panZoom = this.panZoom();
    if (!panZoom || panZoom.isHeld() || !this.selection().length) return;
    panZoom.fit(bounds(this.selection()), { enlarged: true });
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
    const panZoom = this.panZoom();
    // A finger points at nothing once it is lifted.
    if (panZoom && event.pointerType !== 'touch') this.live.point(panZoom.toContent(this.pointer));
  }

  onPointerLeave(): void {
    this.pointer = null;
    this.live.point(null);
  }

  // ── What the others hold ────────────────────────────────

  holder(item: BoardItem): Holder | undefined {
    return this.live.holder(item);
  }

  holderColor({ participant }: Holder): string {
    return cursorColor(participant);
  }

  private free<T extends BoardItem>(items: T[]): T[] {
    return items.filter((item) => !this.live.holder(item));
  }

  private sayHeld(by: Participant | undefined): void {
    this.messages.info(`${by?.name ?? "Quelqu'un"} modifie déjà cet élément`);
  }

  /** Someone was faster, by an instant; or this was left aside for long, and someone took it. */
  private onRefused(hold: number, by: Participant | undefined): void {
    if (hold === this.moving) {
      this.panZoom()?.stopFollowing();
    } else if (hold === this.writing) {
      const text = this.selection().find(({ key }) => key === this.editing());
      // Words already written are not lost: they will be saved over the others'.
      if (text && isText(text) && this.draft() !== text.text) return;
      this.stopEditing();
    } else return;
    this.sayHeld(by);
  }

  private stopMoving(): void {
    if (this.moving !== null) this.store.release(this.moving);
    this.moving = null;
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
  startMove(event: PointerEvent, item: BoardItem): void {
    const { key } = item;
    // A handle is inside its item, and resizes it.
    if (event.button !== 0 || (event.target as Element).closest('.handle')) return;
    if (event.shiftKey) return; // see startBox()
    if (this.live.holder(item)) return;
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
        if (this.moving === null) {
          const dragged = movedWith(this.selected(), this.items());
          const items = this.items().filter((other) => dragged.has(other.key));
          const held = items.map((other) => this.live.holder(other)).find((holder) => holder);
          if (held) {
            this.panZoom()?.stopFollowing();
            this.sayHeld(held.participant);
            return;
          }
          this.dragged.set(dragged);
          this.moving = this.live.hold(items);
        }
        this.live.drag(this.moving, dx, dy);
        this.offset = { x: dx, y: dy };
      },
      end: (moved) => {
        if (moved) this.moveDragged();
        else if (known) this.selected.set(adding ? toggled(before, key) : [key]);
        this.raise();
        this.stopMoving();
      },
      cancel: () => {
        this.dragged.set(new Set());
        this.stopMoving();
      },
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
    this.store.replace(edits.map(({ after }) => after));
    this.store.commit(edits);
  }

  /** The images just used come in front of the others, until the page is loaded again. */
  private raise(): void {
    const images = this.selection().filter(isImage);
    if (images.length) this.store.raise(images.map(({ key }) => key));
  }

  isResizable({ frame }: BoardItem): boolean {
    const scale = this.panZoom()?.view().scale ?? 1;
    return Math.max(frame.width, frame.height) * scale >= MIN_RESIZABLE;
  }

  /** What is on a rectangle stays in place. */
  startResize(event: PointerEvent, { key }: BoardItem, handle: Handle): void {
    if (event.button !== 0) return;
    this.focusBoard(); // first: it may save the words of a text
    const before = this.store.find(key);
    if (!before || this.live.holder(before)) return;
    const show = (frame: Frame) => {
      const item = this.store.find(key);
      if (item) this.store.replace([{ ...item, frame }]);
    };
    const resize = isImage(before) ? scaled : resized;
    this.panZoom()?.follow(event, {
      move: (dx, dy) => {
        const frame = resize(before.frame, handle, dx, dy);
        this.moving ??= this.live.hold([before]);
        this.live.resize(this.moving, frame);
        show(frame);
      },
      end: () => {
        const item = this.store.find(key);
        const { moving } = this;
        this.moving = null;
        if (item) this.change([{ before, after: item }], moving);
        else if (moving !== null) this.store.release(moving);
      },
      cancel: () => {
        show(before.frame);
        this.stopMoving();
      },
    });
  }

  // ── Adding ──────────────────────────────────────────────

  addRectangle(): void {
    const panZoom = this.panZoom();
    if (!panZoom) return;
    const { area } = panZoom.view();
    const size = { width: Math.round(area.width / 2), height: Math.round(area.height / 2) };
    const rectangle: BoardRectangle = {
      key: this.store.newKey(),
      id: null,
      kind: MoodboardItemKind.Rectangle,
      frame: around(panZoom.center(), size),
      color: COLORS[0].value,
    };
    this.store.show(rectangle);
    this.selected.set([rectangle.key]);
    this.store.send(rectangle);
  }

  /** Sent once it has words. */
  addText(): void {
    const panZoom = this.panZoom();
    if (!panZoom) return;
    const size = readableSize(panZoom.view().scale);
    const font = FONT_SIZES[size];
    const text: BoardText = {
      key: this.store.newKey(),
      id: null,
      kind: MoodboardItemKind.Text,
      frame: around(panZoom.center(), { width: font * 12, height: Math.round(font * 1.5) }),
      text: '',
      size,
    };
    this.store.show(text);
    this.selected.set([text.key]);
    this.edit(text);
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
    this.store.addImages(sources, newFrames(sources, center));
  }

  // ── Changing ────────────────────────────────────────────

  setColor(color: string): void {
    this.change(
      this.free(this.selectedRectangles()).map((before) => ({
        before,
        after: { ...before, color },
      })),
    );
  }

  /** The words stay on the same lines: the width follows. */
  setTextSize(size: TextSize): void {
    this.change(
      this.free(this.selectedTexts()).map((before) => {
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
    const holder = this.live.holder(text);
    if (holder) {
      this.sayHeld(holder.participant);
      return;
    }
    this.stopEditing();
    this.writing = this.live.hold([text]);
    this.draft.set(text.text);
    this.editing.set(text.key);
  }

  write(words: string): void {
    this.draft.set(words);
    if (this.writing !== null) this.live.keep(this.writing);
  }

  /** When the field loses the focus. An empty text is not kept; one that was not empty stays as it was. */
  stopEditing(): void {
    const key = this.editing();
    const { writing } = this;
    this.editing.set(null);
    this.writing = null;
    const item = key && this.store.find(key);
    const text = this.draft().trimEnd();
    if (item && isText(item)) {
      if (text.trim() && text !== item.text) {
        this.change([{ before: item, after: { ...item, text } }], writing);
        return;
      }
      if (!text.trim() && !item.text) this.store.hide(item.key);
    }
    if (writing !== null) this.store.release(writing);
  }

  /** Shown at once. The height of a text is only known once it is drawn: saved after that. Then
   * the others can take it. */
  private change(edits: Edit[], hold: number | null = null): void {
    this.store.replace(edits.map(({ after }) => after));
    afterNextRender(
      () => {
        const measured = edits.map(({ before, after }) => ({
          before,
          after: isText(after) ? this.measured(after) : after,
        }));
        this.store.replace(measured.map(({ after }) => after));
        const [first] = measured;
        if (first && isText(first.before) && !first.before.text && isText(first.after)) {
          this.store.send(first.after);
        } else {
          this.store.commit(measured);
        }
        if (hold !== null) this.store.release(hold);
      },
      { injector: this.injector },
    );
  }

  private measured(text: BoardText): BoardText {
    const element = this.board()?.nativeElement.querySelector<HTMLElement>(
      `[data-key="${text.key}"]`,
    );
    const height = Math.max(MIN_SIDE, element?.offsetHeight ?? text.frame.height);
    return { ...text, frame: { ...text.frame, height } };
  }

  // ── Deleting ────────────────────────────────────────────

  /** Without a question, as it can be undone. What is on a rectangle stays. */
  deleteSelected(): void {
    const items = this.deletable();
    if (!items.length) return;
    this.messages.clear();
    this.store.delete(items);
    this.deselectMissing();
  }

  private deselectMissing(): void {
    this.selected.update((keys) => keys.filter((key) => this.store.find(key)));
  }

  // ── Undoing ─────────────────────────────────────────────

  onUndoKey(event: Event): void {
    if (!this.canManage() || isElsewhere(event)) return;
    event.preventDefault();
    this.undo();
  }

  /** Only what was done here, since the page was opened. */
  undo(): void {
    if (!this.canUndo() || this.dragged().size) return;
    this.messages.clear();
    const holder = this.store.undoHeldBy();
    if (holder) {
      this.sayHeld(holder);
      return;
    }
    const restored = this.store.undo();
    if (restored.length) this.selected.set(restored);
    else this.deselectMissing();
  }
}
