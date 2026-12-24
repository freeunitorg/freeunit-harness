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

**Sur votre ordinateur.** Il vous faut git et [Docker](https://docs.docker.com/get-started/get-docker/),
sous Linux, macOS ou WSL dans Windows. S'il vous manque quelque chose, la
[boîte à outils](../toolbox/README.fr.md) propose une courte quête pour chaque outil.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
```

Allez ensuite dans le dossier de cette soirée. Tapez ceci dans le même terminal et appuyez sur
Entrée :

```sh
cd quests/first-evening
```

**Dans un conteneur.** Si vous n'avez que Docker, sur un portable, un serveur ou dans un cloud, le
serveur et les fichiers des quêtes 2 et 3 tiennent dans une seule image. Elle n'est pas encore
publiée, construisez-la donc depuis ce dossier :

```sh
docker build -t freeunit-evening .
docker run -d --name evening -p 127.0.0.1:8080:8080 freeunit-evening
```

Ouvrez <http://localhost:8080/>. Essayez ensuite la quête 3 et envoyez un fichier cassé :

```sh
docker exec evening ./evening apply configs/broken-1.json
```

FreeUnit le refuse et nomme la ligne. C'est ce qui doit arriver. Quand vous avez fini, arrêtez le
conteneur et supprimez-le :

```sh
docker rm -f evening
```

Pour modifier votre page et les réglages dans les quêtes 2 et 3, utilisez `./evening start` comme
expliqué plus bas : FreeUnit voit alors les fichiers de ce dossier.

**Seulement un navigateur ?** Faites l'échauffement et la quête 1. Les quêtes 2 et 3 démarrent un
vrai serveur, et il lui faut un ordinateur avec Docker.

## Échauffement, si vous voulez

Le [plan de la ville](https://freeunit.andypost.dev/town/) est une courte
promenade dans le navigateur : les parties de FreeUnit y sont des lieux et des habitants
d'une ville. Il ne vous faut rien pour la faire, et vous pouvez la sauter. La promenade
s'arrête à la carte 3D avec la même tâche que la quête 1. Si vous l'avez déjà faite
là-bas, commencez ici par la [quête 2](#quête-2-démarrer-le-serveur).

## Quête 1. Suivre une requête

Ouvrez la [carte 3D de FreeUnit](https://freeunit.andypost.dev/town/freeunit-3d/) et
regardez le scénario **Requête**. Il commence tout seul et se répète ; le bouton **Requête** en bas
le relance, et **Pause** l'arrête. Chaque nuage est une partie du serveur, et les étincelles entre
eux sont des messages. Le texte en bas dit ce qui se passe à cet instant.

Observez deux choses : où va la requête quand une application doit travailler, et où elle va
quand la réponse n'est qu'un fichier.

**C'est fini quand** vous pouvez raconter le chemin d'une requête en trois phrases, avec
vos propres mots.

*Plus facile :* montrez les nuages du doigt dans le bon ordre.
*Plus difficile :* trouvez l'endroit où une requête attend son tour.

## Quête 2. Démarrer le serveur

```sh
./evening start
```

La première fois, Docker télécharge FreeUnit. À la fin, vous voyez `FreeUnit is running` et
une adresse. Ouvrez <http://localhost:8080/>.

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
encore, car le serveur garde les derniers bons réglages. Ouvrez
`configs/broken-1.json` dans l'éditeur et regardez la ligne indiquée par le message et celles
au-dessus : l'erreur est souvent un peu plus haut. Réparez-la, enregistrez le fichier et relancez la
même commande, jusqu'à ce que la réponse soit `Reconfiguration done.`

**La deuxième.** Faites de même avec `configs/broken-2.json`. Cette fois, le message ne
nomme pas une ligne mais un endroit dans les réglages. Cherchez ce même mot dans le fichier.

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
| `Docker does not answer` | Démarrez Docker et attendez une minute. |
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
