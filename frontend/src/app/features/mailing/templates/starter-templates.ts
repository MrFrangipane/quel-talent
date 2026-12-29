import { MediaFileResponse } from '../../../core/api/api-client';
import { mediaReference } from '../../media/media-reference';

/** What a new template can start from. */
export interface StarterTemplate {
  label: string;
  /** The whole email. */
  body: string;
}

/** Text and button styles, from the content of the edition or first of the team. */
function head(source: 'edition' | 'team'): string {
  const value = (name: string, otherwise: string) =>
    `${source === 'team' ? `team.${name} or ` : ''}edition.${name} or '${otherwise}'`;
  return `<mj-head>
  <mj-attributes>
    <mj-all font-family="Helvetica, Arial, sans-serif" />
    <mj-text font-size="15px" line-height="1.5" color="{{ ${value('text_color', '#18181b')} }}" />
    <mj-button background-color="{{ ${value('color', '#db2777')} }}" color="{{ (${value('color', '#db2777')})|readable }}" border-radius="6px" font-size="15px" font-weight="bold" />
    <mj-divider border-width="1px" border-color="{{ ${value('color', '#e4e4e7')} }}" />
  </mj-attributes>
</mj-head>`;
}

const EDITION_START = `${head('edition')}

<mj-body background-color="{{ edition.background_color or '#ffffff' }}">

{% if edition.banner %}
<mj-section padding="0">
  <mj-column>
    <mj-image src="{{ edition.banner }}" alt="{{ edition.name }}" padding="0" />
  </mj-column>
</mj-section>
{% endif %}
`;

const TEXT = `<mj-section>
  <mj-column>
    <mj-text>Votre texte</mj-text>
  </mj-column>
</mj-section>`;

const BUTTON = `<mj-section>
  <mj-column>
    <mj-button href="https://…">Libellé du bouton</mj-button>
  </mj-column>
</mj-section>`;

const IMAGE = `<mj-section>
  <mj-column>
    <mj-image src="https://…" alt="Description de l'image" />
  </mj-column>
</mj-section>`;

const BANNER = `<mj-section background-color="{{ edition.color or '#db2777' }}" padding="16px 0">
  <mj-column>
    <mj-text align="center" color="{{ (edition.color or '#db2777')|readable }}" font-size="22px" font-weight="bold">Titre du bandeau</mj-text>
  </mj-column>
</mj-section>`;

const TWO_COLUMNS = `<mj-section>
  <mj-column>
    <mj-text>Colonne de gauche</mj-text>
  </mj-column>
  <mj-column>
    <mj-text>Colonne de droite</mj-text>
  </mj-column>
</mj-section>`;

const DIVIDER = `<mj-section>
  <mj-column>
    <mj-divider />
  </mj-column>
</mj-section>`;

const TEAMS = `{% for t in teams %}
<mj-section>
  <mj-column>
    {% if t.logo %}<mj-image src="{{ t.logo }}" alt="{{ t.name }}" />{% endif %}
    <mj-text font-size="18px" font-weight="bold">{{ t.name }}</mj-text>
    {% if t.description %}<mj-text>{{ t.description }}</mj-text>{% endif %}
    {% if t.details %}<mj-text>
      {% for detail in t.details %}<strong>{{ detail.label }}</strong> {{ detail.value }}<br />{% endfor %}
    </mj-text>{% endif %}
  </mj-column>
</mj-section>
{% endfor %}`;

/** The section showing a file of the media library: an image, or a button that opens a PDF. */
export function mediaBlock(file: Pick<MediaFileResponse, 'key' | 'is_image' | 'width'>): string {
  // Narrower than the column, an image would be stretched.
  const width = file.width && file.width < 550 ? ` width="${file.width}px"` : '';
  const content = file.is_image
    ? `<mj-image src="${mediaReference(file)}" alt="Description de l'image"${width} />`
    : `<mj-button href="${mediaReference(file)}">Télécharger le PDF</mj-button>`;
  return `<mj-section>
  <mj-column>
    ${content}
  </mj-column>
</mj-section>`;
}

/** Complete sections, added at the end of `<mj-body>`: valid wherever the cursor is. */
export const MJML_BLOCKS: { label: string; icon: string; code: string }[] = [
  { label: 'Texte', icon: 'pi pi-align-left', code: TEXT },
  { label: 'Bouton', icon: 'pi pi-link', code: BUTTON },
  { label: 'Image', icon: 'pi pi-image', code: IMAGE },
  { label: 'Bandeau', icon: 'pi pi-bookmark', code: BANNER },
  { label: 'Deux colonnes', icon: 'pi pi-pause', code: TWO_COLUMNS },
  { label: 'Séparateur', icon: 'pi pi-minus', code: DIVIDER },
  { label: 'Toutes les équipes', icon: 'pi pi-users', code: TEAMS },
];

const BODY_END = '</mj-body>';

/** The email with a section at the end of its `<mj-body>`, and where that section starts. */
export function appendSection(email: string, section: string): { email: string; start: number } {
  const end = email.lastIndexOf(BODY_END);
  const before = (end < 0 ? email : email.slice(0, end)).trimEnd();
  const start = before ? before.length + 2 : 0;
  const after = end < 0 ? '' : `\n\n${email.slice(end)}`;
  return { email: `${before ? `${before}\n\n` : ''}${section}${after}`, start };
}

export const STARTER_TEMPLATES: StarterTemplate[] = [
  {
    label: 'Message simple',
    body: `${EDITION_START}
<mj-section>
  <mj-column>
    <mj-text>Bonjour {{ first_name }},</mj-text>
    <mj-text>…</mj-text>
    <mj-text>À bientôt !</mj-text>
  </mj-column>
</mj-section>

</mj-body>`,
  },
  {
    label: 'Message avec bouton',
    body: `${EDITION_START}
<mj-section>
  <mj-column>
    <mj-text>Bonjour {{ first_name }},</mj-text>
    <mj-text>La billetterie de {{ edition.name }} est ouverte.</mj-text>
    <mj-button href="{{ ticket_url }}">Prendre mon billet</mj-button>
    <mj-text>À bientôt !</mj-text>
  </mj-column>
</mj-section>

</mj-body>`,
  },
  {
    label: "Annonce d'équipe",
    body: `${head('team')}

<mj-body background-color="{{ team.background_color or edition.background_color or '#ffffff' }}">

{% if team.banner or edition.banner %}
<mj-section padding="0">
  <mj-column>
    <mj-image src="{{ team.banner or edition.banner }}" alt="{{ team.name or edition.name }}" padding="0" />
  </mj-column>
</mj-section>
{% endif %}

<mj-section>
  <mj-column>
    <mj-text>Bonjour {{ first_name }},</mj-text>
    {% if not team %}<mj-text>Ton équipe sera bientôt annoncée.</mj-text>{% endif %}
  </mj-column>
</mj-section>

{% if team %}
<mj-section background-color="{{ team.color }}" padding="16px 0">
  <mj-column>
    <mj-text align="center" color="{{ team.color|readable }}" font-size="22px" font-weight="bold">
      Tu es dans l'équipe {{ team.name }}
    </mj-text>
  </mj-column>
</mj-section>
<mj-section>
  <mj-column>
    {% if team.logo %}<mj-image src="{{ team.logo }}" alt="" width="160px" />{% endif %}
    <mj-text>{{ team.description }}</mj-text>
    {% if team.details %}<mj-text>
      {% for detail in team.details %}<strong>{{ detail.label }}</strong> {{ detail.value }}<br />{% endfor %}
    </mj-text>{% endif %}
  </mj-column>
</mj-section>
{% endif %}

<mj-section>
  <mj-column>
    <mj-text>Rendez-vous le {{ edition.date }} !</mj-text>
  </mj-column>
</mj-section>

</mj-body>`,
  },
];
