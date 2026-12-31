// Who is on the screenshots, and what the sandbox does not have yet: a member with expenses of their own.
import { APP_URL } from './app.mjs';

export const SLUG = 'lucioles';
const PASSWORD = 'quel-talent'; // of every mock account

async function call(path, { token, method = 'GET', json, form } = {}) {
  const response = await fetch(`${APP_URL}/api/v1${path}`, {
    method,
    headers: {
      'X-Organization': SLUG,
      ...(token && { Authorization: `Bearer ${token}` }),
      ...(json && { 'Content-Type': 'application/json' }),
    },
    body: json ? JSON.stringify(json) : form,
  });
  if (!response.ok)
    throw new Error(`${method} ${path}: ${response.status} ${await response.text()}`);
  const type = response.headers.get('content-type') ?? '';
  if (response.status === 204) return null;
  return type.includes('json') ? response.json() : response.blob();
}

const login = async (name) =>
  (
    await call('/auth/login', {
      method: 'POST',
      json: { email: `${name}@quel-talent.local`, password: PASSWORD },
    })
  ).access_token;

/** The campaign of the sandbox is "sent" as soon as it exists, and SQLite takes one writer at a time. */
async function afterCampaign(action) {
  for (let attempt = 1; ; attempt++) {
    try {
      return await action();
    } catch (error) {
      if (attempt === 6) throw error;
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  }
}

/** @returns the tokens of a treasurer and of a member, and the edition being prepared. */
export async function fillSandbox() {
  const superuser = await login('admin'); // the first to log in
  const { join_secret } = await call('/admin/sandboxes', {
    token: superuser,
    method: 'POST',
    json: { name: 'Festival des Lucioles', slug: SLUG },
  });
  const treasurer = await login('tresorier');
  const member = await login('membre');
  for (const token of [treasurer, member]) {
    await afterCampaign(() => call(`/join/${join_secret}`, { token, method: 'POST' }));
  }

  const [proofs, states] = await Promise.all([
    call('/expense-proofs', { token: treasurer }),
    call('/proof-states', { token: treasurer }),
  ]);
  const state = (name) => states.find((item) => item.name === name).id;
  const pending = proofs.filter((proof) => proof.state.name === 'En attente');
  const { event_id, edition_id, date } = pending[0];

  // Receipts of the past edition, sent again as the member's own.
  const like = (description) => proofs.find((proof) => proof.description === description);
  const receipts = [
    { model: like('Guirlandes et lampions'), state: 'Validé' },
    {
      model: like('Câbles et adhésif'),
      state: 'Rejeté',
      comment: 'La photo est coupée : pouvez-vous la reprendre ?',
    },
    { model: like('Toiles de coton') },
  ];
  for (const { model, state: name, comment = '' } of receipts) {
    const page = await call(`/expense-proofs/${model.id}/pages/0`, { token: treasurer });
    const form = new FormData();
    for (const key of ['department_id', 'expense_type_id', 'amount', 'description']) {
      form.set(key, model[key]);
    }
    form.set('event_id', event_id);
    form.set('edition_id', edition_id);
    form.set('date', date);
    form.set('file', page, 'ticket.jpg');
    const proof = await call('/expense-proofs', { token: member, method: 'POST', form });
    if (name) {
      await call(`/expense-proofs/${proof.id}/review`, {
        token: treasurer,
        method: 'PUT',
        json: { state_id: state(name), comment },
      });
    }
  }
  return { treasurer, member, eventId: event_id, editionId: edition_id };
}
