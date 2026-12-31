import { defineConfig } from 'vitepress';

// The help of the app, for its users. Served by the web image at /help/ (see ../Dockerfile).
export default defineConfig({
  base: '/help/',
  lang: 'fr-FR',
  title: 'Aide de Quel Talent !',
  description: "Tout ce que l'application permet de faire, et comment.",
  cleanUrls: true,
  // The app has no dark mode, nor do the screenshots.
  appearance: false,
  srcExclude: ['README.md'],
  head: [['link', { rel: 'icon', type: 'image/png', href: '/help/logo.png' }]],
  markdown: {
    image: { lazyLoading: true },
    config: (md) => {
      // No line break before « : » or inside « quotes », which the pages write with plain spaces.
      const text = md.renderer.rules.text!;
      md.renderer.rules.text = (...args) =>
        text(...args)
          .replace(/ (?=[:;?!»])/g, '\u00a0')
          .replace(/« /g, '«\u00a0');
    },
  },
  themeConfig: {
    logo: '/logo.png',
    siteTitle: 'Aide',
    sidebar: [
      { text: "Vue d'ensemble", link: '/' },
      { text: 'Premiers pas', link: '/getting-started' },
      {
        text: "L'argent",
        items: [
          { text: 'Dépenses et recettes', link: '/expenses-and-incomes' },
          { text: 'Budgets et statistiques', link: '/budgets' },
        ],
      },
      {
        text: "Préparer l'évènement",
        items: [
          { text: 'Évènements et éditions', link: '/events' },
          { text: 'Planning et tâches', link: '/planning' },
          { text: 'Moodboard', link: '/moodboard' },
        ],
      },
      {
        text: 'Les participants',
        items: [
          { text: 'Participants et équipes', link: '/people' },
          { text: 'Emails et contenu', link: '/emails' },
          { text: 'Questionnaires', link: '/surveys' },
        ],
      },
      { text: 'Configuration', link: '/settings' },
    ],
    outline: { level: [2, 3], label: 'Sur cette page' },
    docFooter: { prev: 'Page précédente', next: 'Page suivante' },
    sidebarMenuLabel: 'Menu',
    returnToTopLabel: 'Retour en haut',
    skipToContentLabel: 'Aller au contenu',
    notFound: {
      title: 'Page introuvable',
      quote: "Cette page d'aide n'existe pas ou a changé d'adresse.",
      linkLabel: "Retour à l'accueil de l'aide",
      linkText: "Voir la vue d'ensemble",
    },
    search: {
      provider: 'local',
      options: {
        translations: {
          button: { buttonText: 'Rechercher', buttonAriaLabel: 'Rechercher' },
          modal: {
            displayDetails: 'Afficher les détails',
            resetButtonTitle: 'Effacer la recherche',
            backButtonTitle: 'Fermer la recherche',
            noResultsText: 'Aucun résultat pour',
            footer: {
              selectText: 'ouvrir',
              navigateText: 'parcourir',
              closeText: 'fermer',
            },
          },
        },
      },
    },
  },
});
