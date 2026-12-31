import { IMoodboardItemResponse, TextSize } from '../../core/api/api-client';
import { Point } from '../../shared/directives/pan-zoom.directive';
import { BoardItem, Frame } from './moodboard-model';

/** What goes through the socket: `live_dto.py` in the backend, which is not in the generated client. */
export interface Participant {
  readonly id: number;
  readonly name: string;
  /** Its rank in `CURSOR_COLORS`. */
  readonly color: number;
}

interface HoldMessage {
  readonly participant: number;
  readonly hold: number;
  readonly ids: number[];
}

/** What someone else saved. */
export type SavedChange =
  | { type: 'added'; items: IMoodboardItemResponse[] }
  | { type: 'moved'; items: (Frame & { id: number })[] }
  | {
      type: 'changed';
      id: number;
      color: string | null;
      text: string | null;
      text_size: TextSize | null;
    }
  | { type: 'deleted'; ids: number[] };

export type LiveEvent =
  | SavedChange
  | { type: 'welcome'; participants: Participant[]; holds: HoldMessage[] }
  | { type: 'joined'; participant: Participant }
  | { type: 'left'; participant: number }
  | { type: 'cursor'; participant: number; at: Point | null }
  | ({ type: 'held' } & HoldMessage)
  | { type: 'refused'; hold: number; by: number }
  | { type: 'dragged'; participant: number; hold: number; by: Point }
  | { type: 'resized'; participant: number; hold: number; frame: Frame }
  | { type: 'released'; participant: number; hold: number };

export type LiveMessage =
  | { type: 'hello'; token: string; organization: string; page: string }
  | { type: 'cursor'; at: Point | null }
  | { type: 'hold'; hold: number; ids: number[] }
  | { type: 'drag'; hold: number; by: Point }
  | { type: 'resize'; hold: number; frame: Frame }
  | { type: 'release'; hold: number };

/** As many as `COLOR_COUNT` in the backend. White can be read on each. */
const CURSOR_COLORS = [
  '#2563eb',
  '#c2410c',
  '#15803d',
  '#be185d',
  '#7c3aed',
  '#0e7490',
  '#a16207',
  '#b91c1c',
];

export function cursorColor({ color }: Participant): string {
  return CURSOR_COLORS[color % CURSOR_COLORS.length];
}

/** Where items being moved or resized are for now. */
export type Preview = { readonly by: Point } | { readonly frame: Frame };

/** What someone else is moving, resizing or writing. */
export interface Hold extends HoldMessage {
  readonly preview: Preview | null;
}

function isSame(a: { participant: number; hold: number }, b: typeof a): boolean {
  return a.participant === b.participant && a.hold === b.hold;
}

export function withHold(holds: Hold[], { participant, hold, ids }: HoldMessage): Hold[] {
  // They say it again from time to time.
  const known = holds.find((other) => isSame(other, { participant, hold }));
  const next = { participant, hold, ids, preview: known?.preview ?? null };
  return known ? holds.map((other) => (other === known ? next : other)) : [...holds, next];
}

export function withPreview(
  holds: Hold[],
  which: { participant: number; hold: number },
  preview: Preview | null,
): Hold[] {
  return holds.map((hold) => (isSame(hold, which) ? { ...hold, preview } : hold));
}

export function withoutHold(holds: Hold[], which: { participant: number; hold: number }): Hold[] {
  return holds.filter((hold) => !isSame(hold, which));
}

/** These items are now really where they were shown. The oldest hold is the one that was saved: its owner may
 * already be moving them again. */
export function withoutPreviewOf(holds: Hold[], ids: number[]): Hold[] {
  const saved = holds.find(
    ({ preview, ids: held }) => preview && held.some((id) => ids.includes(id)),
  );
  return saved ? withPreview(holds, saved, null) : holds;
}

/** The items as the others are moving and resizing them. */
export function previewed(items: BoardItem[], holds: Hold[]): BoardItem[] {
  const previews = new Map<number, Preview[]>();
  for (const { ids, preview } of holds) {
    if (!preview) continue;
    for (const id of ids) previews.set(id, [...(previews.get(id) ?? []), preview]);
  }
  if (!previews.size) return items;
  return items.map((item) => {
    const own = item.id === null ? undefined : previews.get(item.id);
    return own ? { ...item, frame: own.reduce(applied, item.frame) } : item;
  });
}

function applied(frame: Frame, preview: Preview): Frame {
  if ('frame' in preview) return preview.frame;
  return { ...frame, x: frame.x + preview.by.x, y: frame.y + preview.by.y };
}
