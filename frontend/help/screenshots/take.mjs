// Takes every screenshot of the help again, in a new sandbox: `npm run screenshots`. Or only some: `npm run screenshots -- edition roles`.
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

const names = process.argv.slice(2);
const wanted = (name) => !names.length || names.includes(name);

const stopApp = await startApp();
let browser;
try {
  const { treasurer, member, admin, eventId, editionId, joinSecret } = await fillSandbox();
  browser = await chromium.launch({ channel });

  /** Opens a page of the organization as someone, and waits until it shows its content. */
  const open = (token, path, height) => openAddress(token, `/a/${SLUG}${path}`, height);

  /** The same for any address, and without an account when `token` is null. */
  const openAddress = async (token, address, height = HEIGHT, width = WIDTH) => {
    const context = await browser.newContext({
      viewport: { width, height },
      deviceScaleFactor: 1.5,
      locale: 'fr-FR',
      timezoneId: 'Europe/Paris',
      reducedMotion: 'reduce',
    });
    await context.addInitScript(
      ([slug, accessToken, edition]) => {
        if (accessToken) localStorage.setItem('access_token', accessToken);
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

    await page.goto(`${APP_URL}${address}`);
    await settle(page);
    return page;
  };

  const settle = async (page) => {
    // Never reached with the frame of an email on the page: a moment is enough then.
    await page.waitForLoadState('networkidle', { timeout: 3000 }).catch(() => {});
    // What stands for the content while it loads.
    await page.waitForFunction(
      () =>
        document.querySelector('main, p-card') &&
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
  const shots = {
    accueil: async () => shoot('accueil', await open(member, '/home', 640)),
    ...Object.fromEntries(
      [
        ['budget', 'departments'],
        ['ventes', 'tickets-sold', 710],
        ['personnes', 'people'],
        ['planning', 'planning'],
        ['taches', 'tasks'],
        ['moodboard', 'moodboard'],
        ['contenu', 'content', 530],
        ['envois', 'mailing', 530],
        ['questionnaires', 'surveys', 530],
      ].map(([name, widget, height]) => [
        name,
        async () => shoot(name, await open(treasurer, dashboard(widget), height)),
      ]),
    ),
    statistiques: async () => shoot('statistiques', await open(treasurer, '/statistics')),
    'depense-saisie': async () => {
      const page = await open(member, '/submit-expense', 660);
      await page.getByLabel('Description').fill('Lanternes en papier');
      await choose(page, '#submit-department', 'Décoration');
      await choose(page, '#submit-type', 'Achat de matériel');
      await page.getByLabel('Montant').fill('87,60');
      await page.getByLabel('Date').click();
      await page.getByRole('button', { name: "Aujourd'hui" }).click();
      await shoot('depense-saisie', page);
    },
    'mes-depenses': async () =>
      shoot('mes-depenses', await open(member, '/home?tab=expenses', 560)),
    'recette-saisie': async () =>
      shoot('recette-saisie', await open(treasurer, '/submit-income', 760)),
    revue: async () => {
      const page = await open(treasurer, '/review-expenses');
      await page.getByText('Gobelets réutilisables').first().click();
      await shoot('revue', page);
    },
    'budget-detail': async () => {
      const page = await open(treasurer, dashboard('departments'));
      await page.getByLabel('Voir le détail du budget : Décoration').click();
      await shoot('budget-detail', page, page.getByRole('dialog'));
    },
    'moodboard-selection': async () => {
      const page = await open(treasurer, dashboard('moodboard'));
      const frame = page.locator('.item.rectangle').first();
      const { height } = await frame.boundingBox();
      await frame.click({ position: { x: 15, y: height - 15 } }); // clear of what is on it
      await shoot('moodboard-selection', page);
    },
    rejoindre: async () =>
      shoot('rejoindre', await openAddress(null, `/join/${joinSecret}`, 420, 700)),
    'a-faire': async () => shoot('a-faire', await open(member, '/home?tab=todo', 420)),
    edition: async () => {
      const page = await open(admin, '/admin?tab=events');
      const card = page.locator('app-editions-card');
      await card.locator('p-select').click();
      await page.getByRole('option').filter({ hasText: 'Festival des Lucioles' }).click();
      await card.getByLabel(/^Modifier .*Printemps/).click();
      await shoot('edition', page, page.getByRole('dialog'));
    },
    roles: async () => {
      const page = await open(admin, '/admin?tab=users');
      await page.getByLabel(/^Modifier noe/i).click();
      await shoot('roles', page, page.getByRole('dialog'));
    },
    mission: async () => {
      const page = await open(treasurer, dashboard('planning'), 1000);
      await page.getByRole('button', { name: 'Ajouter une mission' }).click();
      const dialog = page.getByRole('dialog');
      await dialog.getByLabel('Titre').fill('Service au bar');
      await dialog.getByLabel('Lieu (facultatif)').fill('Bar');
      await shoot('mission', page, dialog);
    },
    liste: async () => {
      const page = await open(treasurer, dashboard('planning'), 900);
      await page.getByRole('button', { name: 'Ajouter une liste' }).click();
      const dialog = page.getByRole('dialog');
      await dialog.locator('p-select').click();
      await page.getByRole('option', { name: 'Une édition type' }).click();
      await shoot('liste', page, dialog);
    },
    invites: async () => {
      const page = await open(treasurer, dashboard('people'));
      await page.getByRole('button', { name: 'Ajouter des invités' }).click();
      const dialog = page.getByRole('dialog');
      await dialog
        .getByLabel('Liste des invités')
        .fill('alice@example.org;Alice;Martin\nbruno@example.org;Bruno;Petit');
      await dialog.getByLabel('Groupe').fill('Vague 2');
      await shoot('invites', page, dialog);
    },
    'personnes-selection': async () => {
      const page = await open(treasurer, dashboard('people'));
      for (const name of ['Adèle Durand', 'Basile Garcia', 'Capucine Andre']) {
        await page.getByLabel(`Sélectionner ${name}`).click();
      }
      await shoot('personnes-selection', page);
    },
    fiche: async () => {
      const page = await open(treasurer, dashboard('content'), 900);
      await page.getByRole('button', { name: 'Les Noctuelles' }).click();
      await shoot('fiche', page, page.getByRole('dialog'));
    },
    envoi: async () => {
      const page = await open(treasurer, dashboard('people'), 960);
      await page.locator('app-template-picker p-select').click();
      await page.getByRole('option', { name: 'Infos pratiques' }).click();
      await page.getByRole('button', { name: 'Écrire à' }).click();
      await page.getByRole('button', { name: 'Suivant' }).click();
      await shoot('envoi', page);
    },
    modele: async () => {
      const page = await open(treasurer, '/admin?tab=emails');
      await page.getByRole('link', { name: 'Infos pratiques' }).click();
      await page.setViewportSize({ width: WIDTH, height: 960 });
      await page.locator('app-template-preview iframe').waitFor();
      await shoot('modele', page);
    },
    'questionnaire-public': async () => {
      const address = `/expense-report/survey/${SLUG}-repas-et-envies`;
      const page = await openAddress(null, address, 860, 860);
      await page.getByPlaceholder('Exemple : 123456789').fill('2011'); // one of the sandbox
      await page.getByRole('button', { name: 'Continuer' }).click();
      await page.locator('app-survey-attendee-step label').first().click();
      await page.getByRole('button', { name: 'Suivant' }).click();
      await page.getByText('Votre régime alimentaire').waitFor();
      await shoot('questionnaire-public', page);
    },
  };
  const chosen = Object.keys(shots).filter(wanted);
  await Promise.all(
    Array.from({ length: PAGES_AT_ONCE }, async () => {
      while (chosen.length) {
        const name = chosen.shift();
        await shots[name]().catch((error) => {
          console.error(`${name}: ${error.message}`);
          process.exitCode = 1; // the others are still worth taking
        });
      }
    }),
  );

  // Last, as it marks expenses as paid.
  if (wanted('note-de-frais')) {
    const page = await open(treasurer, '/review-expenses', 640);
    await page.locator('p-select').filter({ hasText: 'Membre' }).click();
    await page.getByRole('option', { name: 'Inès Roche' }).click();
    await settle(page);
    await page.screenshot({ path: `${IMAGES}note-de-frais-membre.png` });
    await page.getByRole('button', { name: 'Générer la note de frais' }).click();
    await page.getByText('Le montant total est de').waitFor();
    await shoot('note-de-frais', page, page.getByRole('dialog'));
  }
} finally {
  await browser?.close();
  await stopApp();
}
