# UI guidelines

How the app waits, asks, answers and words things. Each rule has one shared piece of code: use it rather than
PrimeNG directly, and change the rule there.

Paths are relative to `frontend/src/app`.

## Loading

| Situation | Do |
|---|---|
| A page or a dialog loads data | `<app-load-state [state] shape (retry)>` around it, with a `LoadState` (`core/utils/load-state.ts`) |
| It loads again (filter, refresh) | Nothing more: the content stays, with a thin bar above it |
| A button saves or sends | `[loading]` on that button |
| A row's button works | `[loading]` on that button only, not on the whole table |

- Pick the `shape` closest to the content, so that nothing jumps when it arrives.
- A load that fails says so in place, with « Réessayer ». Never a blank page, never a toast.
- No zero and no « Aucun… » before the answer is there.

## Dialogs

- `p-dialog` with `appDialog="window|sm|md|lg|xl|proof"` (`shared/directives/dialog.directive.ts`). It sets the size,
  full screen on phones, and the phone's back gesture.
- `<app-dialog-footer>` for the buttons: delete on the left, then « Annuler », then the main action.
- The main action says what it does: « Enregistrer » to edit, « Créer » for something new, otherwise its own verb.
- `[unsavedChanges]` with a `FormSnapshot` (`core/utils/form-snapshot.ts`): closing a changed form asks first.
- Questions go through `core/utils/confirm.ts`: `askConfirmation`, `confirmDelete`, `confirmDiscard`. The title is the
  action, the message says what is lost and whether it can be restored.
- No dialog just to inform or warn: people close it by habit. Use a banner on the page (see the income form).

## Messages

Everything goes through `Messages` (`core/messages.service.ts`), never PrimeNG's `MessageService`.

| Method | When | Stays |
|---|---|---|
| `error(error)` | An action failed | Until closed, or until the next save |
| `success(text)` | It worked and **the result does not show on screen**: sent, copied | 3 s, 6 s with a detail |
| `warn(text, detail)` | Done, but not entirely; or something to fix first | 8 s |
| `info(text)` | Nothing was done, and here is why | 3 s, 6 s with a detail |
| `undoable({ summary, undo })` | A quick decision that can be taken back | 10 s, with « Annuler » |

- Pass the error itself to `error()`: it finds the wording (`core/utils/api-error.ts`), and never shows the API's
  technical answers.
- Outside a dialog, call `clear()` before saving again, so that the old error goes. `<app-dialog-footer>` does it.
- A page that uses `undoable()` calls `clearUndo()` when it is left.
- What is missing in a form is shown in the form, next to the button or the field.

## Nothing to show

- Class `empty-message` on the `<td>` or `<p>`. No italics.
- Nothing yet: « Aucune dépense pour l'instant. » If the next step is not obvious, add it: « Aucun modèle pour
  l'instant : créez-en un pour envoyer un email. »
- Nothing found: « Aucune dépense ne correspond à cette recherche. » or « … à ces filtres. »

## Tables

- `[stripedRows]="true"` and `styleClass="text-sm"`. The budget and statistics tables have their own look.
- `[rowHover]="true"` only when a click opens the row. Its name is then a real link or button, for the keyboard
  and « Ouvrir dans un nouvel onglet ».
- On phones, many filters go behind one « Filtrer » button; the search stays in sight (see `people-filters`).
- Class `num` on the `<th>` and `<td>` of amounts and counts: on the right, digits aligned.
- Actions come last. If the table can scroll sideways on phones, freeze them: `pFrozenColumn alignFrozen="right"`.
- On phones, hide what is secondary with `hidden md:table-cell`.
- Search with `<app-search-field [(value)]>` (`shared/components/search-field.component.ts`). It says « Rechercher »,
  or what it looks in: « Nom ou email ».

## Icons

| Icon | Means |
|---|---|
| `pi-plus` | Add, create |
| `pi-pencil` | Edit |
| `pi-trash`, red | Delete, even if it can be restored |
| `pi-times` | Close, or take out of a list |
| `pi-undo` | Restore, cancel what was just done |
| `pi-refresh` | Load again, try again |
| `pi-eye` | See the details |
| `pi-ellipsis-v` | More actions |
| `pi-clone` / `pi-copy` | Duplicate / copy to the clipboard |
| `pi-download` / `pi-upload` | Download / choose a file |
| `pi-send` | Send an email |

- « Enregistrer » and « Annuler » have no icon.
- A button in a row is `[text]="true" [rounded]="true" severity="secondary"`, or `danger` to delete.
- A button without text needs an `ariaLabel` that names its target: « Modifier Festival 2026 ».
- It also needs a `pTooltip` with the short version, « Modifier », and `tooltipPosition="top"`. Not the browser's
  `title`, which is only for the full text of something cut short, and for drag handles.

## Hints and toolbars

- What a page or a tab is for: at the top, beside its buttons, `text-color-secondary text-sm`.
- How to use something (gestures, keys, syntax): under it, in a `<small class="text-color-secondary">`. The hint of a
  field too. `<app-zoom-hint>` under a proof that can be zoomed.
- The buttons at the top of a page, a tab or a card are `size="small"`, to leave the room to the content. Those that end
  a form or a dialog keep the normal size.
- An error in a form is `text-red-600`, a warning `text-orange-600`.

## Emojis

- The app's own symbols are icons; what users name has an emoji: events, pôles, types. Proof states are
  the exception: a status with a colour, so an icon, from the short list of `shared/icons.ts`.
- Choose one with `<app-emoji-picker>` (`shared/components/emoji-picker.component.ts`), never a text field. What it
  proposes first is in `shared/emoji-suggestions.ts`.
- Next to the name, the emoji is `aria-hidden="true"`: the name says it all.
- People have no emoji: `<app-person-badge>` shows their initials, in a colour worked out from their account.
  In a list of members, `<app-you-tag>` writes « Vous » next to whoever is logged in.

## Wording

- The interface is in French and says « vous ». Code and comments are in English.
- Évènement, édition, pôle, membre, justificatif, note de frais, email, HelloAsso.
- Capitals keep their accents: Évènement, État, À rembourser, Échec.
- Dates: `30/12/2026`, and with the time `30/12/2026 à 14:05` (`'dd/MM/yyyy à HH:mm'`).
- Numbers, dates and sorted names follow `LOCALE` (`core/utils/locale.ts`): pass it to `Intl`, `localeCompare` and
  `p-input-number`, never `'fr-FR'`.
- Write whole sentences, not pieces put together, and never use a displayed text as a key or in a condition.
- « … », not three dots. Straight apostrophes.
- `plural(count, 'personne')` (`core/utils/plural.ts`), never « personne(s) ».
- A CSV download is « Télécharger (.csv) ».
- Buttons are verbs that name the thing when it could be unclear: « Enregistrer la recette », not « Envoyer ».
