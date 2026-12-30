/** What a piece of a template is, for its color. `expression` is `{{ … }}`, `block` is `{% … %}`. */
export type MjmlTokenKind =
  'plain' | 'tag' | 'attribute' | 'value' | 'comment' | 'expression' | 'block';

export interface MjmlToken {
  kind: MjmlTokenKind;
  text: string;
}

type Rule = [MjmlTokenKind, RegExp];

/**
 * Jinja is replaced before the MJML is read, so it may be anywhere, attribute values included. While
 * one is being typed, only its opening is colored: not everything up to the end of the email.
 */
const JINJA: Rule[] = [
  ['comment', /\{#[\s\S]*?#\}/y],
  ['expression', /\{\{(?:(?!\{[{%#])[\s\S])*?\}\}/y],
  ['block', /\{%(?:(?!\{[{%#])[\s\S])*?%\}/y],
  ['expression', /\{\{/y],
  ['block', /\{%/y],
];

const CONTENT: Rule[] = [
  ...JINJA,
  ['comment', /<!--[\s\S]*?(?:-->|$)/y],
  ['tag', /<\/?[a-z][\w:-]*/iy],
  ['plain', /[^<{]+|[<{]/y],
];

const INSIDE_TAG: Rule[] = [
  ...JINJA,
  ['tag', /\/?>/y],
  ['value', /["']/y],
  ['attribute', /[^\s"'<>/={]+/y],
  ['plain', /\s+|[=/{]/y],
];

/** No `<` in a value: a missing quote does not change the colors of the next tags. */
const VALUE: Record<string, Rule[]> = {
  '"': [...JINJA, ['value', /"|[^"<{]+|\{/y]],
  "'": [...JINJA, ['value', /'|[^'<{]+|\{/y]],
};

/** Cuts a template into colored pieces. Joined together they are the template, whatever it holds. */
export function tokenizeMjml(source: string): MjmlToken[] {
  const tokens: MjmlToken[] = [];
  let rules = CONTENT;
  let position = 0;
  while (position < source.length) {
    const token = nextToken(source, position, rules);
    if (!token) {
      // Only a `<` where a tag or a value was not closed: a new tag starts.
      rules = CONTENT;
      continue;
    }
    position += token.text.length;
    if (rules === CONTENT) {
      if (token.kind === 'tag') rules = INSIDE_TAG;
    } else if (rules === INSIDE_TAG) {
      if (token.kind === 'tag') rules = CONTENT;
      else if (token.kind === 'value') rules = VALUE[token.text];
    } else if (rules === VALUE[token.text]) {
      rules = INSIDE_TAG;
    }
    const last = tokens.at(-1);
    if (last?.kind === token.kind) last.text += token.text;
    else tokens.push(token);
  }
  return tokens;
}

function nextToken(source: string, position: number, rules: Rule[]): MjmlToken | null {
  for (const [kind, pattern] of rules) {
    pattern.lastIndex = position;
    const match = pattern.exec(source);
    if (match) return { kind, text: match[0] };
  }
  return null;
}
