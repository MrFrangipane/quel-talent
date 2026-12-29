import {
  afterNextRender,
  Directive,
  ElementRef,
  inject,
  Injector,
  model,
  signal,
  viewChildren,
} from '@angular/core';

/** What every line being edited has. The key follows it in the list, as it has no id. */
export interface EditableLine {
  key: number;
  title: string;
  note: string;
}

let lastKey = 0;

export function nextLineKey(): number {
  return ++lastKey;
}

/**
 * What the editors of prepared lists share. Enter goes on to the next line; a column can be pasted from a
 * spreadsheet. The title fields are marked `#title`.
 */
@Directive()
export abstract class EditableLines<TLine extends EditableLine> {
  private readonly injector = inject(Injector);

  readonly lines = model.required<TLine[]>();
  /** The line whose note was just opened: the others show theirs once written. */
  readonly withNote = signal<number | null>(null);
  private readonly titles = viewChildren<ElementRef<HTMLInputElement>>('title');

  /** A new line, which keeps from the one above what they often have in common. */
  protected abstract lineAfter(line: TLine | undefined, title: string): TLine;

  hasNote(line: TLine): boolean {
    return !!line.note || this.withNote() === line.key;
  }

  update(line: TLine, change: Partial<TLine>): void {
    this.lines.update((lines) =>
      lines.map((item) => (item.key === line.key ? { ...item, ...change } : item)),
    );
  }

  remove(line: TLine): void {
    this.lines.update((lines) => lines.filter((item) => item.key !== line.key));
  }

  addAfter(index: number): void {
    this.insert(index + 1, [this.lineAfter(this.lines()[index], '')]);
    this.focus(index + 1);
  }

  /** Several rows at once become as many lines. Of a spreadsheet, only the first column is a title. */
  paste(index: number, event: ClipboardEvent): void {
    const titles = (event.clipboardData?.getData('text/plain') ?? '')
      .split(/\r?\n/)
      .map((row) => row.split('\t')[0].trim().slice(0, 255))
      .filter(Boolean);
    if (titles.length < 2) return;
    event.preventDefault();
    const current = this.lines()[index];
    const added = titles.map((title) => this.lineAfter(current, title));
    // An empty line is filled rather than left behind.
    const kept = current.title.trim() ? 1 : 0;
    this.insert(index + kept, added, 1 - kept);
    this.focus(index + kept + added.length - 1);
  }

  private insert(index: number, added: TLine[], replaced = 0): void {
    this.lines.update((lines) => [
      ...lines.slice(0, index),
      ...added,
      ...lines.slice(index + replaced),
    ]);
  }

  protected focus(index: number): void {
    afterNextRender(() => this.titles()[index]?.nativeElement.focus(), {
      injector: this.injector,
    });
  }
}
