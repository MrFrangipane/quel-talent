# Configuration

Les réglages de l'organisation. Chacun voit seulement les onglets que son rôle permet.

| Onglet | Il faut être |
|---|---|
| [Utilisateurs](#users), [Pôles, Données comptables](#finance), [Organisation](#organization) | Admin |
| [Évènements](./events.md) | Organisateur ou Comptable ; Admin pour en créer |
| [Listes](#lists) | Organisateur ou Comptable |
| [Emails](./emails.md#templates) | Communication |

## Inviter et donner un rôle {#users}

1. Dans **Utilisateurs**, cliquez sur **Copier le lien** et envoyez-le.
2. Quand la personne l'a ouvert et s'est connectée, elle apparaît dans la liste, sans rôle.
3. Cliquez sur le crayon à côté de son nom, cochez ses rôles et enregistrez.

![Les rôles d'une personne](./images/roles.png)

::: tip Pensez au rôle Membre
C'est lui, avec Admin, qui permet d'enregistrer ses dépenses. Donnez-le en plus des autres.
:::

- **Quelqu'un s'en va ?** Désactivez **Accès à cette organisation**. Ses dépenses et ses missions passées restent.
- **Le lien a trop circulé ?** **Remplacer le lien** rend l'ancien inutilisable, sans rien changer pour les membres.
- Vous ne pouvez pas vous retirer vous-même le rôle Admin : demandez à un autre admin.

## Pôles et données comptables {#finance}

- **Pôles** : leur nom et leur emoji. Leur budget et leur responsable se choisissent
  [pour chaque édition](./budgets.md#allocate).
- **Types de dépense et de recette** : les catégories proposées dans les formulaires.
- **États des justificatifs** : les étapes d'une dépense, et les règles de chacune.

Un pôle, un type ou un état peut être renommé, mais pas supprimé.

::: warning Ne changez les règles des états qu'en connaissance de cause
Elles décident de ce qui compte dans le budget et de ce qui est remboursé. Renommer un état ou changer sa couleur est sans
risque.
:::

## Listes {#lists}

Les tâches et les missions qui reviennent à chaque édition.

1. Cliquez sur **Nouvelle liste** et donnez-lui un nom (« Soirée »).
2. Ajoutez des tâches et des missions, avec leur jour par rapport à l'évènement.
3. Enregistrez, puis [ajoutez-la à une édition](./planning.md#lists).

## Organisation {#organization}

- **Identité** : le logo et la couleur, repris dans l'application, les emails et les notes de frais.
- **Email de la trésorerie** : il reçoit une copie de chaque note de frais.

### Connecter HelloAsso {#helloasso}

1. Sur HelloAsso, ouvrez la rubrique « API et intégrations » et créez une clé.
2. Recopiez l'**identifiant client** et le **secret client** dans Quel Talent !
3. Ajoutez le nom de votre organisation tel qu'il figure dans l'adresse de sa page HelloAsso.
4. Cliquez sur **Enregistrer les comptes**, puis [associez vos éditions](./events.md#helloasso).

### Connecter Brevo {#brevo}

Brevo est le service qui envoie vos emails. **Sans sa clé, vos envois ne partent pas**, et l'application vous le signale.

1. Dans Brevo, créez une clé d'API et faites vérifier votre adresse d'expédition.
2. Recopiez la clé et l'adresse dans Quel Talent !, puis enregistrez.
3. Envoyez-vous un [test](./emails.md#send) avant le premier vrai envoi.
