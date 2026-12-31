# Emails et contenu

Écrire aux invités et aux participants, avec un email qui reprend le nom, l'équipe et les informations de chacun.

| Vous voulez… | Il faut être |
|---|---|
| [Remplir les fiches](#content) | Organisateur, Comptable ou Communication |
| [Envoyer un email](#send), écrire un [modèle](#templates) | Communication |
| Changer l'[apparence](#style) des emails | Communication |

## Remplir les fiches {#content}

**Évènement › Contenu** contient une fiche pour l'édition et une par équipe. Les emails y prennent leurs textes, leurs
couleurs et leurs images : une correction ici vaut pour tous les envois suivants.

![Une fiche d'équipe et son aperçu dans un email](./images/fiche.png)

1. Cliquez sur une fiche. Le nombre de champs vides est indiqué dessus.
2. Remplissez-la en regardant l'**aperçu** à droite.
3. Enregistrez.

La **Médiathèque** garde les images et les PDF de l'édition.

::: warning Les fichiers de la médiathèque sont publics
Toute personne qui a leur adresse peut les ouvrir, sans compte. N'y mettez rien de confidentiel.
:::

Il vous manque un champ (« Point de rendez-vous ») ? Un admin l'ajoute avec le bouton **Champs**.

## Envoyer un email {#send}

1. Dans **Évènement › Personnes**, filtrez la liste ou cochez des personnes, puis cliquez sur **Écrire**.
2. Choisissez un **modèle** et vérifiez les destinataires. L'application signale ce qui sera vide dans l'email.
3. Cliquez sur **Suivant** : l'aperçu montre l'email tel que chacun le recevra.
4. Cliquez sur **M'envoyer un test** et relisez-le dans votre boîte.
5. Cliquez sur **Envoyer à…**

![L'aperçu d'un email avant son envoi](./images/envoi.png)

::: danger Un email parti ne se rattrape pas
Pendant l'envoi, **Annuler l'envoi** n'arrête que ceux qui attendent encore.
:::

Les personnes désinscrites et celles qui ne viennent pas ne reçoivent rien. En revanche, **un second envoi du même modèle
repart à tout le monde** : pour l'éviter, filtrez d'abord avec **N'a pas reçu…**, ou utilisez **Envoyer aux nouveaux**.

## Suivre un envoi {#follow}

**Évènement › Envois** liste les emails envoyés. Ouvrez-en un pour savoir qui l'a reçu et relire chaque email.

- **Des échecs ?** La colonne **Détail** dit pourquoi. **Relancer les échecs** réessaie à la même adresse : si elle est
  fausse, corrigez-la dans **Personnes**, puis utilisez **Envoyer aux nouveaux**.
- **De nouveaux inscrits ?** **Envoyer aux nouveaux** reprend le même modèle et les mêmes filtres, pour ceux qui ne l'ont
  pas encore reçu. Ce bouton n'existe pas si vous aviez coché les personnes une par une.

## Écrire un modèle {#templates}

Les modèles sont dans **Configuration › Emails** et servent à toutes les éditions.

1. Cliquez sur **Nouveau modèle**, puis choisissez un point de départ, par exemple **Message avec bouton**.
2. Écrivez l'**objet** et le texte. Pour ajouter un bouton ou une image, utilisez **Ajouter à la fin**.
3. Insérez ce qui change d'une personne à l'autre en cliquant sur une **variable**.
4. Vérifiez l'**aperçu**, avec plusieurs personnes : avec et sans équipe, par exemple.

![Un modèle et son aperçu](./images/modele.png)

Un modèle s'écrit en **MJML**, un langage à balises proche du HTML. Pour changer un texte, modifiez ce qui se trouve entre
les balises, sans toucher à celles-ci. Pour une nouvelle mise en page, le plus simple est de **dupliquer** un modèle.

| Variable | Ce qu'elle écrit |
|---|---|
| <code v-pre>{{ first_name }}</code> | Le prénom |
| <code v-pre>{{ edition.date }}</code> | La date de l'édition |
| <code v-pre>{{ team.name }}</code> | L'équipe, rien pour qui n'en a pas |
| <code v-pre>{{ ticket_url }}</code> | L'adresse de la billetterie HelloAsso |

## Apparence et désinscriptions {#style}

Toujours dans **Configuration › Emails** :

- **Apparence des emails** : la police et les couleurs de tous les emails. Celles d'une édition passent avant.
- **Désinscriptions** : les adresses qui ne reçoivent plus rien. Chaque email contient un lien pour se désinscrire ; ne
  réabonnez une personne que si elle vous le demande.
