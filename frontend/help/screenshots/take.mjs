// Takes every screenshot of the help again, in a new sandbox: `npm run screenshots`.
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { APP_URL, startApp } from './app.mjs';
import { fillSandbox, SLUG } from './sandbox.mjs';

const IMAGES = fileURLToPath(new URL('../images/', import.meta.url));
const WIDTH = 1300; // the links of the top bar show from 1280
const HEIGHT = 780;
const PAGES_AT_ONCE = 4;
// An installed browser, so that none is downloaded.
const channel = process.env.BROWSER_CHANNEL ?? (process.platform === 'win32' ? 'msedge' : 'chrome');

const stopApp = await startApp();
let browser;
try {
  const { treasurer, member, eventId, editionId } = await fillSandbox();
  browser = await chromium.launch({ channel });

  /** Opens a page of the app as someone, and waits until it shows its content. */
  const open = async (token, path, height = HEIGHT) => {
    const context = await browser.newContext({
      viewport: { width: WIDTH, height },
      deviceScaleFactor: 1.5,
      locale: 'fr-FR',
      timezoneId: 'Europe/Paris',
      reducedMotion: 'reduce',
    });
    await context.addInitScript(
      ([slug, accessToken, edition]) => {
        localStorage.setItem('access_token', accessToken);
        localStorage.setItem(`current_edition:${slug}`, edition);
        // Only sandboxes have this banner, and only organizations without a Brevo account this warning.
        document.addEventListener('DOMContentLoaded', () =>
          document.head.insertAdjacentHTML(
            'beforeend',
            '<style>app-sandbox-banner, app-mail-sender-badge { display: none !important }</style>',
          ),
        );
      },
      [SLUG, token, JSON.stringify({ eventId, editionId })],
    );
    const page = await context.newPage();
    page.setDefaultTimeout(15_000);
    await page.goto(`${APP_URL}/a/${SLUG}${path}`);
    await settle(page);
    return page;
  };

  const settle = async (page) => {
    await page.waitForLoadState('networkidle');
    // What stands for the content while it loads.
    await page.waitForFunction(
      () =>
        document.querySelector('main') &&
        !document.querySelector('.p-skeleton, .p-progressspinner'),
    );
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(400); // charts and dialogs that appear
  };

  /** Shoots the window or an element, then closes the page. */
  const shoot = async (name, page, element = page) => {
    await settle(page);
    await element.screenshot({ path: `${IMAGES}${name}.png`, animations: 'disabled' });
    await page.context().close();
  };

  const choose = async (page, select, option) => {
    await page.locator(`p-select:has(${select})`).click();
    await page.getByRole('option', { name: option }).click();
  };

  const dashboard = (widget) => `/event-dashboard?dashboard_widget=${widget}`;

  // Independent: none changes the data.
  const shots = [
    async () => shoot('accueil', await open(member, '/home', 420)),
    ...[
      ['budget', 'departments'],
      ['ventes', 'tickets-sold', 710],
      ['personnes', 'people'],
      ['planning', 'planning'],
      ['taches', 'tasks'],
      ['moodboard', 'moodboard'],
      ['contenu', 'content', 530],
      ['envois', 'mailing', 530],
      ['questionnaires', 'surveys', 530],
    ].map(
      ([name, widget, height]) =>
        async () =>
          shoot(name, await open(treasurer, dashboard(widget), height)),
    ),
    async () => shoot('statistiques', await open(treasurer, '/statistics')),

    async () => {
      const page = await open(member, '/submit-expense', 660);
      await page.getByLabel('Description').fill('Lanternes en papier');
      await choose(page, '#submit-department', 'Décoration');
      await choose(page, '#submit-type', 'Achat de matériel');
      await page.getByLabel('Montant').fill('87,60');
      await page.getByLabel('Date').click();
      await page.getByRole('button', { name: "Aujourd'hui" }).click();
      await shoot('depense-saisie', page);
    },
    async () => shoot('mes-depenses', await open(member, '/home?tab=expenses', 560)),
    async () => shoot('recette-saisie', await open(treasurer, '/submit-income', 760)),
    async () => {
      const page = await open(treasurer, '/review-expenses');
      await page.getByText('Gobelets réutilisables').first().click();
      await shoot('revue', page);
    },
    async () => {
      const page = await open(treasurer, dashboard('departments'));
      await page.getByLabel('Voir le détail du budget : Décoration').click();
      await shoot('budget-detail', page, page.getByRole('dialog'));
    },
  ];
  await Promise.all(
    Array.from({ length: PAGES_AT_ONCE }, async () => {
      while (shots.length) await shots.shift()();
    }),
  );

  // Last, as it marks expenses as paid.
  const page = await open(treasurer, '/review-expenses', 640);
  await page.locator('p-select').filter({ hasText: 'Membre' }).click();
  await page.getByRole('option', { name: 'Inès Roche' }).click();
  await settle(page);
  await page.screenshot({ path: `${IMAGES}note-de-frais-membre.png` });
  await page.getByRole('button', { name: 'Générer la note de frais' }).click();
  await page.getByText('Le montant total est de').waitFor();
  await shoot('note-de-frais', page, page.getByRole('dialog'));
} finally {
  await browser?.close();
  await stopApp();
}
