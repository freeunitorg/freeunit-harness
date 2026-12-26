# Votre machine aide

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · [Deutsch](README.de.md) · Français · [Українська](README.uk.md)

*Cette traduction a été faite par Claude, et aucune personne de langue maternelle française
ne l'a encore relue. Si vous voyez une erreur, dites-le-nous dans les
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Votre ordinateur peut vérifier FreeUnit pour de vrai. Une seule commande regarde ce qui est installé
et propose les tâches qui conviennent. C'est un premier essai avec quatre tâches.

Il vous faut git pour récupérer ce dépôt, Python 3.9 ou plus récent, et l'un des deux : Java 11 ou
plus récent, ou [Docker](https://docs.docker.com/get-started/get-docker/).

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness/quests/your-machine
./job
```

Sous Windows, écrivez `py job` au lieu de `./job`. Pour l'instant, la commande elle-même ne répond
qu'en anglais.

## La première tâche

```sh
./job run request-round-trip
```

FreeUnit transmet une requête à une application et rapporte la réponse. Plusieurs programmes le font
en même temps, et leurs étapes peuvent se mélanger dans des milliers d'ordres. La tâche les parcourt
tous dans un petit modèle, 115 550 états, et vérifie que chaque requête reçoit sa réponse une seule
fois. Le modèle est écrit en
[TLA+](https://github.com/andypost/freeunit-model/tree/main/formal). C'est un modèle du code, pas le
code lui-même.

Cela prend de 10 à 60 secondes. La commande montre ce qu'elle va faire et demande avant de commencer.

## Trois autres tâches

- `./job run old-bug` vérifie le modèle d'une ancienne version qui contenait un vrai bug. La
  vérification doit le trouver. Vous voyez ainsi qu'elle peut échouer et qu'elle ne dit pas « tout va
  bien » à n'importe quoi.
- `./job run three-requests` parcourt un million d'états : trois requêtes, un worker et un signal qui
  ne doit pas se perdre. Cela prend de 1 à 5 minutes.
- `./job run big-one` parcourt 19 millions d'états : deux workers, deux requêtes et toutes les
  minuteries. Cela prend de 10 à 40 minutes, 1,5 Go de mémoire et autant sur le disque. Personne
  d'autre que nous ne l'a encore lancée, votre résultat a donc de la valeur.

## Comparez avec un proche

Le résultat est un petit fichier dans `results/`. Il porte un numéro de contrôle : la même tâche avec
le même résultat donne le même numéro sur n'importe quel ordinateur. Mettez deux fichiers côte à
côte :

```sh
./job compare mine.json yours.json
```

Le numéro montre que deux résultats sont égaux. Il ne prouve pas qui a fait le travail : n'importe
qui peut copier un fichier. C'est pourquoi un résultat ne compte que lorsqu'une autre personne le
répète.

Si la commande dit `This is NOT the result we published` (ce n'est pas le résultat que nous avons
publié), relancez la tâche. Si rien ne change,
[dites-le-nous](https://github.com/freeunitorg/freeunit-harness/issues) et joignez le fichier.

## Ce qui tourne sur votre ordinateur

- Seulement les tâches de [jobs.json](jobs.json). Chacune nomme un commit exact et les sommes de
  contrôle de ses fichiers. Un fichier avec une autre somme n'est pas utilisé.
- Avec Docker, la tâche n'a pas de réseau et ne voit que ses propres fichiers.
- Avec Java, c'est un programme normal avec vos droits, sans conteneur. Si vous avez les deux et
  voulez utiliser Docker, ajoutez `--with docker`.
- Une tâche a une limite de temps et de mémoire. D'ordinaire, elle prend la moitié des threads du
  processeur ; avec `--threads 1`, elle en prend moins.
- `Ctrl+C` l'arrête.
- Rien n'est envoyé. Le fichier de résultat contient le système, le type de processeur et la durée,
  et aucun nom.

Pour tout enlever, supprimez les dossiers `cache` et `results`. L'image Java reste dans Docker
jusqu'à ce que vous la supprimiez avec `docker image rm`.
