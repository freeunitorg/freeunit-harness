# Première soirée : regarder à l'intérieur d'un serveur

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · [Deutsch](README.de.md) · Français · [Українська](README.uk.md)

*Cette traduction a été faite par Claude, et aucune personne de langue maternelle française
ne l'a encore relue. Si vous voyez une erreur, [dites-le-nous](#dites-le-nous).*

Trois courtes quêtes pour qui n'a jamais regardé à l'intérieur d'un serveur. Vous allez
suivre le voyage d'une requête, démarrer FreeUnit avec votre propre page, puis casser ses
réglages et les réparer. Pas besoin de savoir programmer, ni d'avoir un modèle d'IA.

FreeUnit est un fork de NGINX Unit maintenu par la communauté. C'est un serveur : un
programme qui attend des requêtes et y répond par une page, un fichier ou le résultat d'une
application.

C'est une première version, toute neuve. Si vous restez bloqué, cela nous est utile de le
savoir : voir [Dites-le-nous](#dites-le-nous).

## Où le faire

**Dans le navigateur.** Il vous faut un compte GitHub.

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/freeunitorg/freeunit-harness?quickstart=1)

GitHub ouvre un éditeur avec un terminal, une fenêtre où l'on tape des commandes. Le premier
démarrage prend quelques minutes. Codespaces offre un
[quota mensuel gratuit](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces).
Quand vous avez fini, arrêtez ou supprimez le codespace pour qu'il ne le consomme pas.

**Sur votre ordinateur.** Il vous faut git et [Docker](https://docs.docker.com/get-started/get-docker/),
sous Linux, macOS ou WSL dans Windows.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
```

Dans les deux cas, allez dans le dossier de cette soirée :

```sh
cd quests/first-evening
```

## Échauffement, si vous voulez

Le [plan de la ville](https://claude.ai/artifact/SsctSW2zTyuQwVaiyrH7az) est une courte
promenade dans le navigateur : les parties de FreeUnit y sont des lieux et des habitants
d'une ville. Il ne vous faut rien pour la faire, et vous pouvez la sauter. La promenade
s'arrête à la carte 3D avec la même tâche que la quête 1. Si vous l'avez déjà faite
là-bas, commencez ici par la [quête 2](#quête-2-démarrer-le-serveur).

## Quête 1. Suivre une requête

Ouvrez la [carte 3D de FreeUnit](https://claude.ai/artifact/6439ppbEhypfMdUKHPXBbW) et
lancez le scénario **Requête**. Chaque nuage est une partie du serveur, et les étincelles
entre eux sont des messages.

Observez deux choses : où va la requête quand une application doit travailler, et où elle va
quand la réponse n'est qu'un fichier.

**C'est fini quand** vous pouvez raconter le chemin d'une requête en trois phrases, sans regarder.

*Plus facile :* montrez les nuages du doigt dans le bon ordre.
*Plus difficile :* trouvez l'endroit où une requête attend son tour.

## Quête 2. Démarrer le serveur

```sh
./evening start
```

La première fois, Docker télécharge FreeUnit. À la fin, vous voyez `FreeUnit is running` et
une adresse. Ouvrez <http://localhost:8080/>. Dans Codespaces, ouvrez l'onglet **Ports** et
choisissez l'adresse du port 8080.

Vous voyez « Hello, I am running ». Ouvrez maintenant `page/index.html` dans l'éditeur,
changez les mots, enregistrez le fichier et rechargez la page.

C'est le chemin court de la quête 1 : le routeur prend votre fichier et l'envoie. Aucune
application ne travaille ici.

**C'est fini quand** le navigateur affiche vos propres mots.

*Plus facile :* changez seulement le titre.
*Plus difficile :* ajoutez un deuxième fichier, `page/about.html`, et ouvrez-le dans le navigateur.

## Quête 3. Casser et réparer

FreeUnit prend ses réglages dans un fichier. Regardez `configs/start.json` : `listeners` dit
où le serveur attend, et `routes` dit ce qu'il fait d'une requête. Trois copies de ce fichier
sont cassées, chacune à sa façon.

**La première.**

```sh
./evening apply configs/broken-1.json
```

FreeUnit refuse le fichier et vous indique la ligne. Rechargez votre page : elle marche
encore, car le serveur garde les derniers bons réglages. Réparez le fichier et appliquez-le
de nouveau, jusqu'à ce que la réponse soit `Reconfiguration done.`

**La deuxième.** Faites de même avec `configs/broken-2.json`. Cette fois, le message ne
nomme pas une ligne mais un endroit dans les réglages.

**La troisième.** Appliquez `configs/broken-3.json`. FreeUnit l'accepte, mais la page a
disparu. Les réglages sont corrects dans leur forme, et pourtant faux. Comparez le fichier
avec `configs/start.json` et trouvez la différence.

**C'est fini quand** les trois fichiers sont réparés et que la page est revenue.

*Bloqué depuis dix minutes ?* `./evening apply configs/start.json` fait revenir la page, et
les [réponses](#réponses) se trouvent plus bas.
*Plus difficile :* cassez le fichier d'une quatrième façon et devinez le message avant de le voir.

Quand vous avez fini :

```sh
./evening stop
```

## Dites-le-nous

Écrivez dans les [Discussions](https://github.com/freeunitorg/freeunit/discussions) à quelle
étape vous vous êtes arrêté et ce que vous avez vu. « Je n'ai pas compris ce mot » est un bon
rapport. « Tout a marché » est utile aussi.

## Si quelque chose ne va pas

| Vous voyez | Faites ceci |
|---|---|
| `Docker does not answer` | Démarrez Docker et attendez une minute. Dans un nouveau codespace, attendez la fin de l'installation. |
| `port is already allocated` ou `address already in use` | Un autre programme occupe le port 8080. Prenez-en un autre : `PORT=8081 ./evening start`, et ouvrez ce port. |
| `FreeUnit is already running` | `./evening stop`, puis redémarrez. |
| La page n'a pas changé | Enregistrez le fichier, puis rechargez la page. |

## Réponses

<details>
<summary>Afficher les réponses de la quête 3</summary>

1. `broken-1.json` : il manque une virgule après la `}` qui ferme `listeners`. FreeUnit
   nomme la ligne 8, où il a trouvé le mot suivant. La virgule doit se trouver avant, à la
   ligne 6.
2. `broken-2.json` : `"pass": "roads"` ne mène nulle part. La section s'appelle `routes`.
3. `broken-3.json` : le dossier est `/www/page`, pas `/www/pages`. FreeUnit ne vérifie pas
   que le dossier existe, vous ne l'apprenez donc que par la page 404.

</details>
