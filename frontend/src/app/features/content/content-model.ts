import {
  ContentFieldResponse,
  ContentScope,
  EditionContentRequest,
  EditionContentResponse,
  FieldType,
  TeamResponse,
} from '../../core/api/api-client';

/** What is being filled in: the edition's sheet or a team's. They have the same shape. */
export interface Sheet {
  scope: ContentScope;
  content: EditionContentResponse | TeamResponse;
}

/** What emails call it: an edition has its own name unless another was chosen. */
export function sheetName(content: Sheet['content']): string {
  return content.name || ('default_name' in content ? content.default_name : '');
}

export const CORE_COLORS = [
  { key: 'color', label: 'Couleur' },
  { key: 'secondary_color', label: 'Couleur secondaire' },
  { key: 'background_color', label: 'Fond' },
  { key: 'text_color', label: 'Texte' },
] as const;

export const CORE_IMAGES = [
  { key: 'banner_url', label: 'Bannière' },
  { key: 'logo_url', label: 'Logo' },
] as const;

export type CoreKey =
  (typeof CORE_COLORS)[number]['key'] | (typeof CORE_IMAGES)[number]['key'] | 'description';

const CORE: readonly { key: CoreKey; label: string }[] = [
  ...CORE_COLORS,
  ...CORE_IMAGES,
  { key: 'description', label: 'Description' },
];

export const FIELD_TYPES: { value: FieldType; label: string }[] = [
  { value: FieldType.Text, label: 'Texte court' },
  { value: FieldType.Long_text, label: 'Texte long' },
  { value: FieldType.Image, label: 'Image' },
  { value: FieldType.Link, label: 'Lien' },
];

export function fieldsOf(
  scope: ContentScope,
  fields: ContentFieldResponse[],
): ContentFieldResponse[] {
  return fields.filter((field) => field.scope === scope);
}

/** An edition without them has those of every email (Configuration › Emails). */
const DEFAULTED: readonly CoreKey[] = ['color', 'background_color', 'text_color'];

/** Labels of what is not filled in; `fields` are those of the sheet's scope. */
export function emptyLabels(
  scope: ContentScope,
  content: EditionContentRequest | EditionContentResponse | TeamResponse,
  fields: ContentFieldResponse[],
): string[] {
  return [
    ...CORE.filter(
      ({ key }) =>
        !content[key]?.trim() && !(scope === ContentScope.Edition && DEFAULTED.includes(key)),
    ).map(({ label }) => label),
    ...fields.filter(({ key }) => !content.field_values?.[key]?.trim()).map(({ label }) => label),
  ];
}
