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
  markdown: { image: { lazyLoading: true } },
  themeConfig: {
    logo: '/logo.png',
    siteTitle: 'Aide',
    sidebar: [
      { text: "Vue d'ensemble", link: '/' },
      { text: 'Dépenses et recettes', link: '/expenses-and-incomes' },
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
