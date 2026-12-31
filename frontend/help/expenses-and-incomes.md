# Dépenses et recettes

Du ticket de caisse au remboursement : un membre enregistre sa dépense, un trésorier la vérifie, puis génère la note de
frais.

| Vous voulez… | Il faut être |
|---|---|
| [Enregistrer une dépense](#expense) et [la suivre](#follow) | Membre |
| [Vérifier les dépenses](#review) et [rembourser un membre](#report) | Comptable |
| [Enregistrer une recette](#income) | Comptable |

Un admin peut tout faire. Dans cette page, un **trésorier** est une personne qui a le rôle Comptable ou Admin.

## Enregistrer une dépense {#expense}

1. Ouvrez **Dépense** dans le menu.
2. Vérifiez l'**évènement** et l'**édition**, puis remplissez les **détails**.
3. Ajoutez le **justificatif** : une photo (JPG, PNG) ou un PDF, de 15 Mo maximum.
4. Cliquez sur **Enregistrer la dépense**. Le formulaire est prêt pour la suivante.

![Le formulaire d'une dépense](./images/depense-saisie.png)

::: tip Pour être remboursé sans aller-retour
Le montant doit être celui du justificatif, et la photo doit montrer la date et le total. Écrivez ce que vous avez
acheté (« Lanternes en papier »), pas « Divers ».
:::

**Dépense interne** : à cocher seulement si l'achat a été payé avec le compte de l'organisation. Elle compte dans le
budget du pôle, mais personne n'est remboursé, et elle n'apparaît pas dans vos dépenses.

## Suivre ses dépenses {#follow}

Vos dépenses sont dans **Accueil › Dépenses**. Le **solde** est ce qui doit encore vous être remboursé, dépenses en
attente comprises.

![Les dépenses d'un membre, chacune avec son état](./images/mes-depenses.png)

| État | Ce que cela veut dire | Pouvez-vous la modifier ? |
|---|---|---|
| **En attente** | Un trésorier doit la vérifier | Oui |
| **Validé** | Elle sera dans votre prochaine note de frais | Non |
| **Rejeté** | Elle est refusée : cliquez sur l'icône pour lire pourquoi | Oui |
| **Payé** | Elle est dans une note de frais | Non |

- **Dépense rejetée ?** Ouvrez-la, corrigez-la et enregistrez : elle repart en vérification. Le justificatif ne peut pas
  être remplacé : si c'est lui le problème, supprimez la dépense et enregistrez-en une nouvelle.
- **Erreur dans une dépense validée ?** Demandez à un trésorier de la repasser en attente.

Ces états sont ceux de départ : les admins peuvent les adapter dans *Configuration › Données comptables*.

## Vérifier les dépenses {#review}

1. Ouvrez **Revue** dans le menu. La liste montre les dépenses de l'édition choisie en haut à droite ; cochez **Tous les
   évènements** pour les voir toutes.
2. Cliquez sur une dépense et comparez le justificatif avec les détails. Ici, le ticket indique 45 € et non 54 € :

   ![Une dépense à vérifier, le justificatif à côté des détails](./images/revue.png)

3. Corrigez les détails si besoin : la correction est enregistrée avec votre décision.
4. Choisissez **Validé** ou **Rejeté**. Un rejet demande un commentaire, que le membre pourra lire.

La dépense suivante s'ouvre aussitôt. En cas d'erreur, **Annuler** reste affiché quelques secondes.

- **Personne ne traite ses propres dépenses**, pas même un admin : il faut un autre trésorier.
- Les dépenses payées, rejetées et internes sont masquées : cochez **Payées / Rejetées** ou **Internes** pour les voir.
- Une dépense en attente compte déjà dans le budget de son pôle. Une dépense rejetée n'y compte plus.

## Rembourser un membre {#report}

Une note de frais réunit toutes les dépenses validées d'un membre pour une édition.

1. Dans **Revue**, choisissez l'édition en haut à droite, puis le **membre**.

   ![Les dépenses d'un membre, et le bouton qui génère sa note de frais](./images/note-de-frais-membre.png)

2. Cliquez sur **Générer la note de frais…** Les dépenses en attente n'en feront pas partie.
3. **Faites le virement depuis votre banque** : l'application ne le fait pas. Elle propose un intitulé à copier.

   ![La note de frais générée, avec son montant et l'intitulé du virement](./images/note-de-frais.png)

Le PDF, avec les justificatifs, est envoyé au membre et à l'email du trésorier (*Configuration › Organisation*).

::: warning Générer la note marque les dépenses comme payées
Elles sont alors verrouillées : plus personne ne peut les modifier. Vérifiez la liste avant de cliquer.
:::

**L'email n'est pas arrivé ?** Cochez **Payées / Rejetées**, ouvrez une des dépenses de la note, puis cliquez sur
**Renvoyer l'email**.

## Enregistrer une recette {#income}

1. Ouvrez **Recette** dans le menu.
2. Remplissez le formulaire, comme pour une dépense. Un justificatif est obligatoire ici aussi.
3. Choisissez un **pôle**, ou aucun :

   - **Aucun pôle** : une recette générale (subvention, billetterie). Elle compte dans le résultat de l'édition, dans
     aucun budget.
   - **Un pôle** : de l'argent qu'il peut dépenser à nouveau (ventes du bar, merch). Elle s'ajoute à son budget.

![Le formulaire d'une recette](./images/recette-saisie.png)

Une recette n'a pas besoin d'être vérifiée : elle compte tout de suite. Les ventes HelloAsso ne deviennent pas des
recettes toutes seules : enregistrez le versement quand vous le recevez.

## Corriger ou supprimer {#fix}

Dans **Évènement › Budget & pôles**, le bouton **€** d'un pôle liste ses dépenses et ses recettes. Les recettes sans pôle
sont dans **Détail**, sous *Recettes générales*.

![Les dépenses d'un pôle](./images/budget-detail.png)

Une dépense ou une recette supprimée ne compte plus, mais peut être restaurée. Celles d'une note de frais ne peuvent plus
être ni modifiées ni supprimées.
