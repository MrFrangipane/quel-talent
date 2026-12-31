import {
  DestroyRef,
  Directive,
  ElementRef,
  inject,
  input,
  NgZone,
  output,
  signal,
} from '@angular/core';

export interface Point {
  readonly x: number;
  readonly y: number;
}

export interface Area extends Point {
  readonly width: number;
  readonly height: number;
}

/** What is on screen, in the units of the content. */
export interface View {
  readonly scale: number;
  readonly area: Area;
}

/** Distances are in the units of the content, since the start. */
export interface Drag {
  /** Outside Angular's zone, and only once the pointer has really moved. */
  move(dx: number, dy: number): void;
  end(moved: boolean): void;
  /** A second finger came: it was a pinch. Or `stopFollowing()` was called. */
  cancel(): void;
}

interface Finger extends Point {
  readonly start: Point;
  /** Moved too much to be a click. */
  readonly moved: boolean;
}

const NOTHING: Drag = { move: () => {}, end: () => {}, cancel: () => {} };
const START: View = { scale: 1, area: { x: 0, y: 0, width: 0, height: 0 } };
const BUTTON_STEP = 1.3;
const ANIMATION = '200ms';
/** Zoom of a wheel per pixel. A pinch on a trackpad comes as small steps, with Ctrl. */
const WHEEL_SPEED = 0.002;
const PINCH_SPEED = 0.01;
/** So that one notch never jumps, whatever the mouse. */
const MAX_WHEEL_STEP = 0.25;
const LINE = 33;
/** Below this, in pixels, a hand that shakes. */
const SLACK = { mouse: 3, touch: 8 };
const SETTLED_AFTER = 100;

/**
 * Drag to pan, wheel or pinch to zoom, around the pointer. It draws nothing: it sets `--x`, `--y`, `--scale` and
 * `--duration` on its element, whose content uses them:
 *
 *     position: absolute; top: 0; left: 0; transform-origin: 0 0;
 *     transform: translate(var(--x), var(--y)) scale(var(--scale));
 *     transition: transform var(--duration);
 *
 * The element needs `touch-action: none`. It may change size at any time.
 */
@Directive({ selector: '[appPanZoom]', exportAs: 'panZoom' })
export class PanZoomDirective {
  readonly minScale = input(0.05);
  readonly maxScale = input(4);
  /** When the element changes size, what was in the middle stays there. Not for a content that is laid out again
   * with the element. */
  readonly keepsCenter = input(false);
  /** A click on the background, or on what does not `follow()` the pointer. */
  readonly tapped = output<void>();

  private readonly settled = signal(START);
  /** Follows with a short delay, so that nothing is computed again during a gesture. */
  readonly view = this.settled.asReadonly();

  private readonly element: HTMLElement = inject(ElementRef).nativeElement;
  private readonly zone = inject(NgZone);
  private x = 0;
  private y = 0;
  private scale = 1;
  private readonly fingers = new Map<number, Finger>();
  private drag: { id: number; handlers: Drag } | null = null;
  private frame = 0;
  private timer = 0;
  /** Of the element, once it is known. */
  private size: { width: number; height: number } | null = null;

  constructor() {
    const listeners = new AbortController();
    const { signal } = listeners;
    this.zone.runOutsideAngular(() => {
      this.element.addEventListener('pointerdown', (event) => this.onDown(event), { signal });
      this.element.addEventListener('wheel', (event) => this.onWheel(event), {
        signal,
        passive: false,
      });
      // The pointer may leave the element.
      document.addEventListener('pointermove', (event) => this.onMove(event), { signal });
      document.addEventListener('pointerup', (event) => this.onUp(event), { signal });
      document.addEventListener('pointercancel', (event) => this.onUp(event, true), { signal });
    });
    const observer = this.zone.runOutsideAngular(() => new ResizeObserver(() => this.onResize()));
    observer.observe(this.element);
    inject(DestroyRef).onDestroy(() => {
      listeners.abort();
      observer.disconnect();
      cancelAnimationFrame(this.frame);
      clearTimeout(this.timer);
    });
    this.apply(false);
  }

  /** To call on `pointerdown`, from the element or inside it: this pointer moves something, not the view. */
  follow(event: PointerEvent, handlers: Drag): void {
    // Already known when it is called from the element itself.
    const others = [...this.fingers.keys()].some((id) => id !== event.pointerId);
    if (!others) this.drag = { id: event.pointerId, handlers };
  }

  /** What is being moved goes back, and the pointer does nothing more until it is down again. */
  stopFollowing(): void {
    if (!this.drag) return;
    const { id, handlers } = this.drag;
    this.drag = { id, handlers: NOTHING };
    this.zone.run(() => handlers.cancel());
  }

  /** A finger is down, or a button of the mouse: the element should not move now. */
  isHeld(): boolean {
    return this.fingers.size > 0;
  }

  /** Where a point of the screen (`clientX`, `clientY`) is in the content. */
  toContent(point: Point): Point {
    const { x, y } = this.local(point);
    return { x: (x - this.x) / this.scale, y: (y - this.y) / this.scale };
  }

  /** The middle of the view, in the content. */
  center(): Point {
    const { x, y } = this.middle();
    return { x: (x - this.x) / this.scale, y: (y - this.y) / this.scale };
  }

  zoomIn(): void {
    this.zoomAt(this.middle(), this.scale * BUTTON_STEP, true);
  }

  zoomOut(): void {
    this.zoomAt(this.middle(), this.scale / BUTTON_STEP, true);
  }

  /** Back to where it started, at once. */
  reset(): void {
    this.x = 0;
    this.y = 0;
    this.scale = this.allowed(1);
    this.apply(false);
  }

  /** Shows a whole area. Without `enlarged`, a small one stays at 100 %. */
  fit(area: Area, { margin = 40, animated = true, enlarged = false } = {}): void {
    const { clientWidth, clientHeight } = this.element;
    this.scale = this.allowed(
      Math.min(
        enlarged ? this.maxScale() : 1,
        (clientWidth - 2 * margin) / area.width,
        (clientHeight - 2 * margin) / area.height,
      ),
    );
    this.x = clientWidth / 2 - (area.x + area.width / 2) * this.scale;
    this.y = clientHeight / 2 - (area.y + area.height / 2) * this.scale;
    this.apply(animated);
  }

  private onDown(event: PointerEvent): void {
    if (event.button !== 0) {
      this.drag = null;
      return;
    }
    const point = this.local(event);
    this.fingers.set(event.pointerId, { ...point, start: point, moved: false });
    if (this.fingers.size > 1) this.cancelDrag();
  }

  private onMove(event: PointerEvent): void {
    const before = this.fingers.get(event.pointerId);
    if (!before) return;
    if (event.pointerType === 'mouse' && !event.buttons) {
      this.onUp(event); // released where the page could not see it
      return;
    }
    const point = this.local(event);
    const { start } = before;
    const slack = event.pointerType === 'touch' ? SLACK.touch : SLACK.mouse;
    const moved = before.moved || distance(start, point) > slack;
    const pinch = this.pinch();
    this.fingers.set(event.pointerId, { ...point, start, moved });

    if (pinch) {
      const after = this.pinch()!;
      this.x += after.x - pinch.x;
      this.y += after.y - pinch.y;
      this.zoomAt(after, (this.scale * after.spread) / pinch.spread);
    } else if (this.drag) {
      if (!moved) return;
      const { x, y } = point;
      this.drag.handlers.move((x - start.x) / this.scale, (y - start.y) / this.scale);
    } else {
      this.x += point.x - before.x;
      this.y += point.y - before.y;
      this.apply(false);
    }
  }

  private onUp(event: PointerEvent, cancelled = false): void {
    const finger = this.fingers.get(event.pointerId);
    if (!finger) return;
    const alone = this.fingers.size === 1;
    this.fingers.delete(event.pointerId);
    // The finger that stays goes on panning: it is no longer a click.
    this.fingers.forEach((other, id) => this.fingers.set(id, { ...other, moved: true }));
    if (this.drag) {
      if (cancelled) {
        this.cancelDrag();
        return;
      }
      const { handlers } = this.drag;
      this.drag = null;
      this.zone.run(() => handlers.end(finger.moved));
    } else if (alone && !finger.moved && !cancelled) {
      this.zone.run(() => this.tapped.emit());
    }
  }

  private cancelDrag(): void {
    const handlers = this.drag?.handlers;
    this.drag = null;
    if (handlers) this.zone.run(() => handlers.cancel());
  }

  private onWheel(event: WheelEvent): void {
    event.preventDefault(); // the page would scroll, or zoom
    const pixels = event.deltaY * (event.deltaMode === WheelEvent.DOM_DELTA_LINE ? LINE : 1);
    const step = -pixels * (event.ctrlKey ? PINCH_SPEED : WHEEL_SPEED);
    const limited = Math.max(-MAX_WHEEL_STEP, Math.min(MAX_WHEEL_STEP, step));
    this.zoomAt(this.local(event), this.scale * Math.exp(limited));
  }

  /** Before the browser paints: the content is never seen out of place. */
  private onResize(): void {
    const { clientWidth: width, clientHeight: height } = this.element;
    const before = this.size;
    this.size = { width, height };
    if (before && this.keepsCenter()) {
      this.x += (width - before.width) / 2;
      this.y += (height - before.height) / 2;
      this.draw(false);
    }
    this.settleSoon();
  }

  /** The point between the first two fingers, and how far apart they are. */
  private pinch(): (Point & { spread: number }) | null {
    const [a, b] = this.fingers.values();
    if (!b) return null;
    return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, spread: Math.max(1, distance(a, b)) };
  }

  /** What is under the point stays under it. */
  private zoomAt(point: Point, wanted: number, animated = false): void {
    const scale = this.allowed(wanted);
    this.x = point.x - ((point.x - this.x) * scale) / this.scale;
    this.y = point.y - ((point.y - this.y) * scale) / this.scale;
    this.scale = scale;
    this.apply(animated);
  }

  private allowed(scale: number): number {
    return Math.max(this.minScale(), Math.min(this.maxScale(), scale));
  }

  private apply(animated: boolean): void {
    this.zone.runOutsideAngular(() => {
      cancelAnimationFrame(this.frame);
      this.frame = requestAnimationFrame(() => this.draw(animated));
    });
    this.settleSoon();
  }

  private draw(animated: boolean): void {
    const { style } = this.element;
    style.setProperty('--duration', animated ? ANIMATION : '0ms');
    style.setProperty('--x', `${this.x}px`);
    style.setProperty('--y', `${this.y}px`);
    style.setProperty('--scale', `${this.scale}`);
  }

  private settleSoon(): void {
    this.zone.runOutsideAngular(() => {
      clearTimeout(this.timer);
      this.timer = window.setTimeout(() => this.settle(), SETTLED_AFTER);
    });
  }

  private settle(): void {
    const { x, y, scale } = this;
    const { clientWidth, clientHeight } = this.element;
    const area = {
      x: -x / scale,
      y: -y / scale,
      width: clientWidth / scale,
      height: clientHeight / scale,
    };
    this.zone.run(() => this.settled.set({ scale, area }));
  }

  private local(point: Point): Point {
    const { left, top } = this.element.getBoundingClientRect();
    return { x: point.x - left, y: point.y - top };
  }

  private middle(): Point {
    return { x: this.element.clientWidth / 2, y: this.element.clientHeight / 2 };
  }
}

function distance(a: Point, b: Point): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}
