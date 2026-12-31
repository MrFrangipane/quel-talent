# Planning et tâches

Une **mission** a lieu à un moment (tenir le bar de 18 h à 20 h). Une **tâche** est à finir avant une date (commander les
fûts).

| Vous voulez… | Il faut être |
|---|---|
| Consulter, cocher vos propres tâches | Membre |
| Modifier les missions et les tâches d'un pôle | [Responsable ou adjoint](./budgets.md#allocate) de ce pôle |
| Tout modifier | Organisateur ou Comptable |

## Ajouter une mission {#mission}

1. Dans **Évènement › Planning**, cliquez sur **Mission**.
2. Donnez un titre, puis un pôle, un jour et des heures. Tapez l'heure comme elle vient : `9h`, `14h30`, `minuit`.
3. Indiquez le nombre de **personnes nécessaires** : la mission est marquée **À pourvoir** tant qu'il en manque.

![La fenêtre d'une nouvelle mission](./images/mission.png)

- **Des créneaux qui se suivent ?** Cochez **Créer une série de missions qui se suivent** et donnez leur durée. De 16 h à
  22 h par tranches de 120 min, vous obtenez trois missions.
- **Après minuit ?** Gardez le jour où la soirée commence. L'application précise de quelle nuit il s'agit.

## Affecter des personnes {#assign}

Cliquez sur **+** dans la mission et choisissez un nom. Le champ reste ouvert pour le suivant.

![Le planning, avec les places à pourvoir et les conflits d'horaire](./images/planning.png)

- **Quelqu'un manque dans la liste ?** Il lui faut un compte et un rôle dans l'organisation : un admin
  [l'invite](./settings.md#users).
- **Ajouter une précision** (« arrive à 16 h ») ou **retirer** quelqu'un : cliquez sur son nom.
- **Le triangle orange** signale une personne attendue à deux endroits à la fois. C'est un avertissement : rien n'est
  bloqué.
- Le filtre **à pourvoir** ne garde que les missions où il manque quelqu'un.

Chacun retrouve ses missions dans son **Accueil**, mais **l'application n'envoie pas d'email** : prévenez les personnes.

## Imprimer le planning {#print}

Cliquez sur **Imprimer**, puis choisissez une présentation : **par moment**, pour l'afficher sur place, ou **par
personne**, avec les missions et les tâches de chacun.

## Suivre les tâches {#tasks}

1. Dans **Évènement › Tâches**, tapez la tâche, choisissez une échéance, puis cliquez sur **Ajouter**.
2. Cliquez sur **Responsable** pour dire qui s'en occupe. Il n'y en a qu'un par tâche.
3. Cochez-la quand elle est faite. En cas d'erreur, **Annuler** reste affiché quelques secondes.

![Les tâches, celles en retard d'abord](./images/taches.png)

Le crayon permet de changer le pôle, l'échéance, ou d'ajouter une note.

## Réutiliser une liste {#lists}

Ce qui revient à chaque édition se prépare une fois dans **Configuration › Listes** : des tâches et des missions placées
par rapport au jour de l'évènement (« 30 jours avant », « Veille »).

1. Dans **Planning** ou **Tâches**, cliquez sur **Ajouter une liste**.
2. Choisissez-la : ses dates sont calculées pour votre édition.
3. Décochez ce qui ne vous sert pas, puis ajoutez le reste.

![Une liste, avec ses dates calculées pour l'édition](./images/liste.png)

Ce qui est ajouté est ensuite indépendant : modifier la liste ne change pas les éditions qui l'ont déjà reçue.
