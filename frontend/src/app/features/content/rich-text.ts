/** Texts are saved with marks (`**bold**`, `__italic__`), which the server formats in the emails. */

function escapeHtml(text: string): string {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function formatLine(line: string): string {
  return line.replace(/\*\*(.+?)\*\*|__(.+?)__/g, (_, bold, italic) =>
    bold ? `<b>${formatLine(bold)}</b>` : `<i>${formatLine(italic)}</i>`,
  );
}

export function marksToHtml(text: string): string {
  return escapeHtml(text).split('\n').map(formatLine).join('<br>');
}

interface Run {
  text: string;
  bold: boolean;
  italic: boolean;
}

/** What the browser built while the person typed, back to a text with marks. */
export function elementToMarks(root: Node): string {
  const lines: Run[][] = [[]];
  const isBlock = (node: Node) => /^(DIV|P|LI|UL|OL|H[1-6])$/.test(node.nodeName);
  const visit = (node: Node, bold: boolean, italic: boolean): void => {
    if (node.nodeType === Node.TEXT_NODE) {
      const text = (node.nodeValue ?? '').replace(/[\n\u200b]/g, '').replace(/\u00a0/g, ' ');
      if (text) lines[lines.length - 1].push({ text, bold, italic });
      return;
    }
    if (node.nodeName === 'BR') {
      // The last <br> of a block only makes the browser show an empty line.
      const closesBlock = !node.nextSibling && node.parentNode && isBlock(node.parentNode);
      if (!closesBlock) lines.push([]);
      return;
    }
    if (isBlock(node) && node !== root && node.previousSibling) lines.push([]);
    const style = (node as HTMLElement).style;
    const weight = style?.fontWeight;
    const isBold = /^(B|STRONG)$/.test(node.nodeName) || weight === 'bold' || Number(weight) >= 600;
    const isItalic = /^(I|EM)$/.test(node.nodeName) || style?.fontStyle === 'italic';
    node.childNodes.forEach((child) => visit(child, bold || isBold, italic || isItalic));
    const next = node.nextSibling;
    if (isBlock(node) && node !== root && next && !isBlock(next)) lines.push([]);
  };
  visit(root, false, false);
  return lines.map(writeLine).join('\n').trimEnd();
}

function writeLine(runs: Run[]): string {
  const merged: Run[] = [];
  for (const run of runs) {
    const last = merged[merged.length - 1];
    if (last && last.bold === run.bold && last.italic === run.italic) last.text += run.text;
    else merged.push({ ...run });
  }
  return merged
    .map(({ text, bold, italic }) => {
      if (!text.trim()) return text;
      const inner = italic ? `__${text}__` : text;
      return bold ? `**${inner}**` : inner;
    })
    .join('');
}
