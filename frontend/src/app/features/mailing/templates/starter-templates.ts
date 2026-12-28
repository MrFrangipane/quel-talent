/** What a new template can start from. */
export interface StarterTemplate {
  label: string;
  body: string;
}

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

const BANNER = `<mj-section background-color="#db2777" padding="16px 0">
  <mj-column>
    <mj-text align="center" color="#ffffff" font-size="22px" font-weight="bold">Titre du bandeau</mj-text>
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

/** Complete sections, added at the end of the content: valid wherever the cursor is. */
export const MJML_BLOCKS: { label: string; icon: string; code: string }[] = [
  { label: 'Texte', icon: 'pi pi-align-left', code: TEXT },
  { label: 'Bouton', icon: 'pi pi-link', code: BUTTON },
  { label: 'Image', icon: 'pi pi-image', code: IMAGE },
  { label: 'Bandeau', icon: 'pi pi-bookmark', code: BANNER },
  { label: 'Deux colonnes', icon: 'pi pi-pause', code: TWO_COLUMNS },
  { label: 'Séparateur', icon: 'pi pi-minus', code: DIVIDER },
];

export const STARTER_TEMPLATES: StarterTemplate[] = [
  {
    label: 'Message simple',
    body: `<mj-section>
  <mj-column>
    <mj-text>Bonjour {{ first_name }},</mj-text>
    <mj-text>…</mj-text>
    <mj-text>À bientôt !</mj-text>
  </mj-column>
</mj-section>`,
  },
  {
    label: 'Message avec bouton',
    body: `<mj-section>
  <mj-column>
    <mj-text>Bonjour {{ first_name }},</mj-text>
    <mj-text>La billetterie de {{ event.name }} est ouverte.</mj-text>
    <mj-button href="{{ ticket_url }}">Prendre mon billet</mj-button>
    <mj-text>À bientôt !</mj-text>
  </mj-column>
</mj-section>`,
  },
  {
    label: "Annonce d'équipe",
    body: `<mj-section>
  <mj-column>
    <mj-text>Bonjour {{ first_name }},</mj-text>
  </mj-column>
</mj-section>

{% if team %}
<mj-section background-color="{{ team.color }}" padding="16px 0">
  <mj-column>
    <mj-text align="center" color="#ffffff" font-size="22px" font-weight="bold">
      Tu es dans l'équipe {{ team.name }}
    </mj-text>
  </mj-column>
</mj-section>
{% else %}
<mj-section>
  <mj-column>
    <mj-text>Ton équipe sera bientôt annoncée.</mj-text>
  </mj-column>
</mj-section>
{% endif %}

<mj-section>
  <mj-column>
    <mj-text>Rendez-vous le {{ occurrence.date }} !</mj-text>
  </mj-column>
</mj-section>`,
  },
];
