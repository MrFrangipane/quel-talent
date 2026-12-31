# Questionnaires

Poser des questions aux participants (régime alimentaire, ateliers…), par un lien qui s'ouvre sans compte.

Il faut être **Organisateur** ou **Comptable**.

## Partager et lire les réponses {#answers}

![Un questionnaire et son nombre de réponses](./images/questionnaires.png)

1. Dans **Évènement › Questionnaires**, ouvrez le menu **⋮**, puis **Copier le lien**. Envoyez-le aux participants.
2. **Voir les réponses** les affiche en tableau. **Réponses manquantes** dit qui n'a pas encore répondu.
3. **Télécharger (.csv)** les exporte pour un tableur.
4. Quand vous n'attendez plus rien, choisissez **Verrouiller** dans le menu **⋮** : les réponses restent visibles, mais
   plus personne ne peut les changer.

## Ce que voit un participant {#public}

![Le questionnaire, une fois le participant reconnu](./images/questionnaire-public.png)

1. Il entre son **numéro de commande HelloAsso**, indiqué dans l'email de HelloAsso.
2. Il choisit son nom parmi les billets de la commande.
3. Il répond. Avec le même lien, il peut revenir corriger ses réponses.

**Sans billet, on ne peut pas répondre** : un questionnaire ne convient pas à des invités qui n'ont pas encore acheté.

## Créer un questionnaire {#create}

::: warning Pour l'instant, cette partie est technique
Les questions s'écrivent en JSON, un format de texte strict. Le plus simple est de partir d'un questionnaire qui existe :
ouvrez **Modifier**, copiez son contenu, puis collez-le dans le nouveau.
:::

1. Cliquez sur **Nouveau questionnaire**.
2. Choisissez l'**identifiant** : il fait partie du lien, et **ne pourra plus changer**.
3. Donnez un titre, puis écrivez les questions.
4. Cliquez sur **Créer**, puis sur **Ouvrir** pour vérifier.

```json
{
  "pages": [
    {
      "key": "repas",
      "title": "Les repas",
      "questions": [
        {
          "key": "regime",
          "label": "Votre régime alimentaire",
          "type": "radio",
          "required": true,
          "options": [
            { "label": "Je mange de tout", "value": "tout" },
            { "label": "Végétarien", "value": "vegetarien" }
          ]
        },
        { "key": "allergie", "label": "Avez-vous une allergie ?", "type": "boolean" },
        {
          "key": "allergie_detail",
          "label": "Laquelle ?",
          "type": "text",
          "visible_if": { "question_key": "allergie", "operator": "is_true" }
        }
      ]
    }
  ]
}
```

| `type` | La question |
|---|---|
| `text`, `textarea` | Un texte court, un texte long |
| `boolean` | Oui ou non |
| `radio`, `select` | Un seul choix, en liste visible ou déroulante |
| `checkboxes` | Plusieurs choix |
| `rank` | Des choix à classer |

- `options` est obligatoire pour les choix, et interdit pour les autres types.
- Chaque `key` est unique. Ne la changez plus une fois les premières réponses arrivées : elles y sont rattachées.
- `visible_if` n'affiche la question que selon la réponse à une autre.
