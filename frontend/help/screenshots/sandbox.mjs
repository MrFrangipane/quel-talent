// Who is on the screenshots, and what the sandbox does not have yet: a member with expenses of their own.
import { APP_URL } from './app.mjs';

export const SLUG = 'lucioles';
const PASSWORD = 'quel-talent'; // of every mock account

/** Retried: the campaign of the sandbox is "sent" as soon as it exists, and SQLite takes one writer at a time. */
async function call(path, options) {
  for (let attempt = 1; ; attempt++) {
    try {
      return await callOnce(path, options);
    } catch (error) {
      if (attempt === 6 || !error.locked) throw error;
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  }
}

async function callOnce(path, { token, method = 'GET', json, form } = {}) {
  const response = await fetch(`${APP_URL}/api/v1${path}`, {
    method,
    headers: {
      'X-Organization': SLUG,
      ...(token && { Authorization: `Bearer ${token}` }),
      ...(json && { 'Content-Type': 'application/json' }),
    },
    body: json ? JSON.stringify(json) : form,
  });
  if (!response.ok) {
    const message = `${method} ${path}: ${response.status} ${await response.text()}`;
    throw Object.assign(new Error(message), { locked: response.status === 500 });
  }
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

/** @returns the tokens of a treasurer, of a member and of an admin, the edition being prepared, the join link's secret. */
export async function fillSandbox() {
  const superuser = await login('admin'); // the first to log in
  const { id: sandboxId, join_secret } = await call('/admin/sandboxes', {
    token: superuser,
    method: 'POST',
    json: { name: 'Festival des Lucioles', slug: SLUG },
  });
  const treasurer = await login('tresorier');
  const member = await login('membre');
  for (const token of [treasurer, member, superuser]) {
    await call(`/join/${join_secret}`, { token, method: 'POST' });
  }

  const { id: adminId } = await call('/auth/me', { token: superuser });
  await call(`/admin/organizations/${sandboxId}/admins/${adminId}`, {
    token: superuser,
    method: 'PUT',
  });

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

  // Something to do for the member too.
  const { id: memberId } = await call('/auth/me', { token: member });
  const [{ tasks }, { missions }] = await Promise.all([
    call(`/editions/${edition_id}/tasks`, { token: treasurer }),
    call(`/editions/${edition_id}/planning`, { token: treasurer }),
  ]);
  const json = { user_id: memberId };
  const task = tasks.find((item) => item.title === 'Trouver un photographe');
  await call(`/tasks/${task.id}/assignee`, { token: treasurer, method: 'PUT', json });
  const mission = missions.findLast((item) => item.title === 'Service au bar');
  await call(`/missions/${mission.id}/assignments`, { token: treasurer, method: 'POST', json });

  return {
    treasurer,
    member,
    admin: superuser,
    eventId: event_id,
    editionId: edition_id,
    joinSecret: join_secret,
  };
}
