import { IMoodboardItemResponse, MoodboardItemKind, TextSize } from '../../core/api/api-client';
import { Area, Point, View } from '../../shared/directives/pan-zoom.directive';

/** Where something is on the canvas, in pixels at 100 %. */
export type Frame = Area;

interface Item {
  /** Its own from the start: what was just added has no id until it is saved. */
  readonly key: string;
  readonly id: number | null;
  readonly frame: Frame;
}

export interface BoardImage extends Item {
  readonly kind: MoodboardItemKind.Image;
  readonly small: string;
  readonly large: string;
}

/** A coloured area. What is on it moves with it. */
export interface BoardRectangle extends Item {
  readonly kind: MoodboardItemKind.Rectangle;
  readonly color: string;
}

/** Its height follows from its words: the one of its frame is what was measured. */
export interface BoardText extends Item {
  readonly kind: MoodboardItemKind.Text;
  readonly text: string;
  readonly size: TextSize;
}

export type BoardItem = BoardImage | BoardRectangle | BoardText;

export const COLORS = [
  { value: '#64748b', label: 'Gris' },
  { value: '#ec4899', label: 'Rose' },
  { value: '#f97316', label: 'Orange' },
  { value: '#eab308', label: 'Jaune' },
  { value: '#22c55e', label: 'Vert' },
  { value: '#3b82f6', label: 'Bleu' },
  { value: '#8b5cf6', label: 'Violet' },
] as const;

/** `sign`: how large the « A » of its button is, in rem. */
export const TEXT_SIZES = [
  { value: TextSize.Small, label: 'Petit', sign: 0.8 },
  { value: TextSize.Medium, label: 'Moyen', sign: 1.1 },
  { value: TextSize.Large, label: 'Grand', sign: 1.5 },
];

/** In pixels at 100 %. */
export const FONT_SIZES: Record<TextSize, number> = {
  [TextSize.Small]: 20,
  [TextSize.Medium]: 40,
  [TextSize.Large]: 96,
};
/** On screen, below this, a new text would be hard to read. */
const MIN_READABLE = 14;
/** The server refuses less than 10, which could hardly be grabbed. */
export const MIN_SIDE = 20;

/** A new image fits in a square of this side: the images of a moodboard look alike. */
const NEW_SIDE = 360;
const GAP = 20;
/** Longest side of the small version (`SMALL_SIDE` in the backend). */
const SMALL_SIDE = 500;
/** Longest side the server keeps (`LARGE_SIDE` in the backend). */
const LARGE_SIDE = 2000;
const HEAVY_BYTES = 2 * 1024 * 1024;

export function toBoardItem(item: IMoodboardItemResponse, key = `item-${item.id}`): BoardItem {
  const { id, x, y, width, height, kind } = item;
  const place = { key, id, frame: { x, y, width, height } };
  switch (kind) {
    case MoodboardItemKind.Image:
      return { ...place, kind, small: item.small_url!, large: item.large_url! };
    case MoodboardItemKind.Rectangle:
      return { ...place, kind, color: item.color! };
    case MoodboardItemKind.Text:
      return { ...place, kind, text: item.text!, size: item.text_size! };
  }
}

export function isImage(item: BoardItem): item is BoardImage {
  return item.kind === MoodboardItemKind.Image;
}

export function isRectangle(item: BoardItem): item is BoardRectangle {
  return item.kind === MoodboardItemKind.Rectangle;
}

export function isText(item: BoardItem): item is BoardText {
  return item.kind === MoodboardItemKind.Text;
}

function surface({ width, height }: Frame): number {
  return width * height;
}

/** From the bottom to the top: the rectangles, a large one never hiding a smaller one; the images; the texts. */
export function stacked(items: BoardItem[]): BoardItem[] {
  return [
    ...items.filter(isRectangle).sort((a, b) => surface(b.frame) - surface(a.frame)),
    ...items.filter(isImage),
    ...items.filter(isText),
  ];
}

function isOn(frame: Frame, rectangle: Frame): boolean {
  const x = frame.x + frame.width / 2;
  const y = frame.y + frame.height / 2;
  return (
    surface(frame) < surface(rectangle) &&
    x >= rectangle.x &&
    x <= rectangle.x + rectangle.width &&
    y >= rectangle.y &&
    y <= rectangle.y + rectangle.height
  );
}

/**
 * What moves when these items are dragged: themselves, and what is on the rectangles among them. A smaller item is
 * on a rectangle when its center is, and a rectangle that is carried brings what is on it.
 */
export function movedWith(dragged: string[], items: BoardItem[]): Set<string> {
  const moved = new Set(dragged);
  // Those found on the way are visited too: a Set goes through what is added to it.
  for (const key of moved) {
    const rectangle = items.find((item) => item.key === key);
    if (!rectangle || !isRectangle(rectangle)) continue;
    items
      .filter(({ frame }) => isOn(frame, rectangle.frame))
      .forEach((item) => moved.add(item.key));
  }
  return moved;
}

/** Which sides a handle moves. */
export interface Handle {
  readonly x: -1 | 0 | 1;
  readonly y: -1 | 0 | 1;
}

/** The opposite side, or corner, stays where it is. */
function withSize(frame: Frame, { x, y }: Handle, width: number, height: number): Frame {
  // 0 when that side stays, 1 when the other one does, and half for both.
  const left = (1 - x) / 2;
  const top = (1 - y) / 2;
  return {
    x: Math.round(frame.x + (frame.width - width) * left),
    y: Math.round(frame.y + (frame.height - height) * top),
    width,
    height,
  };
}

export function resized(frame: Frame, handle: Handle, dx: number, dy: number): Frame {
  const width = Math.max(MIN_SIDE, Math.round(frame.width + handle.x * dx));
  const height = Math.max(MIN_SIDE, Math.round(frame.height + handle.y * dy));
  return withSize(frame, handle, width, height);
}

/** Keeps the proportions. From a side, it grows as much on both sides of the middle. */
export function scaled(frame: Frame, handle: Handle, dx: number, dy: number): Frame {
  const { width, height } = frame;
  const wanted = Math.max(
    handle.x ? (width + handle.x * dx) / width : 0,
    handle.y ? (height + handle.y * dy) / height : 0,
  );
  const ratio = Math.max(wanted, MIN_SIDE / Math.min(width, height));
  return withSize(frame, handle, Math.round(width * ratio), Math.round(height * ratio));
}

function overlap(a: Frame, b: Frame): boolean {
  return a.x < b.x + b.width && a.x + a.width > b.x && a.y < b.y + b.height && a.y + a.height > b.y;
}

function contains(outer: Frame, inner: Frame): boolean {
  return (
    inner.x >= outer.x &&
    inner.y >= outer.y &&
    inner.x + inner.width <= outer.x + outer.width &&
    inner.y + inner.height <= outer.y + outer.height
  );
}

/**
 * What a box drawn on the canvas selects: all it touches, but only the rectangles that are entirely in it. The
 * others are what the items to select are on.
 */
export function boxed(box: Frame, items: BoardItem[]): string[] {
  return items
    .filter((item) => (isRectangle(item) ? contains : overlap)(box, item.frame))
    .map(({ key }) => key);
}

/** Between two opposite corners. */
export function boxFrom({ x, y }: Point, dx: number, dy: number): Frame {
  return {
    x: Math.min(x, x + dx),
    y: Math.min(y, y + dy),
    width: Math.abs(dx),
    height: Math.abs(dy),
  };
}

/** Around everything. */
export function bounds(items: BoardItem[]): Frame {
  const x = Math.min(...items.map(({ frame }) => frame.x));
  const y = Math.min(...items.map(({ frame }) => frame.y));
  return {
    x,
    y,
    width: Math.max(...items.map(({ frame }) => frame.x + frame.width)) - x,
    height: Math.max(...items.map(({ frame }) => frame.y + frame.height)) - y,
  };
}

/** The smallest size that can be read at this zoom. */
export function readableSize(scale: number): TextSize {
  const readable = TEXT_SIZES.find(({ value }) => FONT_SIZES[value] * scale >= MIN_READABLE);
  return readable?.value ?? TextSize.Large;
}

/**
 * The small version, unless it would look blurred at this zoom. Only for what is on screen: hundreds of large
 * images at once would freeze the page.
 */
export function imageUrl({ frame, small, large }: BoardImage, { scale, area }: View): string {
  const visible = overlap(frame, area);
  const shown = Math.max(frame.width, frame.height) * scale * devicePixelRatio;
  return visible && shown > SMALL_SIDE ? large : small;
}

export function sameFrame(a: Frame, b: Frame): boolean {
  return a.x === b.x && a.y === b.y && a.width === b.width && a.height === b.height;
}

/** Around a point; several images added together are laid out in rows, without covering each other. */
export function newFrames(sizes: { width: number; height: number }[], center: Point): Frame[] {
  const columns = Math.ceil(Math.sqrt(sizes.length));
  const rows = Math.ceil(sizes.length / columns);
  const step = NEW_SIDE + GAP;
  return sizes.map((size, index) => {
    const ratio = Math.min(1, NEW_SIDE / Math.max(size.width, size.height));
    // The server refuses what could no longer be grabbed.
    const width = Math.max(20, Math.round(size.width * ratio));
    const height = Math.max(20, Math.round(size.height * ratio));
    const column = (index % columns) - (columns - 1) / 2;
    const row = Math.floor(index / columns) - (rows - 1) / 2;
    return {
      x: Math.round(center.x + column * step - width / 2),
      y: Math.round(center.y + row * step - height / 2),
      width,
      height,
    };
  });
}

export function imageFiles(data: DataTransfer | null): File[] {
  return [...(data?.files ?? [])].filter((file) => file.type.startsWith('image/'));
}

export interface ReadImage {
  readonly file: Blob;
  readonly name: string;
  readonly width: number;
  readonly height: number;
}

/**
 * The size of an image, made lighter when it is worth it: the clipboard holds photos as PNG, often over
 * 10 MB. Fails when the browser cannot read it.
 */
export async function readImage(file: File): Promise<ReadImage> {
  const bitmap = await createImageBitmap(file);
  try {
    const { width, height } = bitmap;
    const ratio = Math.min(1, LARGE_SIDE / Math.max(width, height));
    const original = { file, name: file.name, width, height };
    if (ratio === 1 && file.size <= HEAVY_BYTES) return original;
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(width * ratio));
    canvas.height = Math.max(1, Math.round(height * ratio));
    const context = canvas.getContext('2d');
    if (!context) return original;
    context.imageSmoothingQuality = 'high';
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const lighter = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob(resolve, 'image/webp', 0.92),
    );
    return lighter && lighter.size < file.size ? { ...original, file: lighter } : original;
  } finally {
    bitmap.close();
  }
}
