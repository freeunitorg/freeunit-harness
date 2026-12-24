# Boîte à outils : installez les outils sur votre ordinateur

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · [Deutsch](README.de.md) · Français · [Українська](README.uk.md)

*Cette traduction a été faite par Claude, et aucune personne de langue maternelle française
ne l'a encore relue. Si vous voyez une erreur, dites-le-nous dans les
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

De courtes quêtes, une par outil. Chacune installe un outil, prouve qu'il marche et vous donne
une petite chose à faire avec. Faites-les dans l'ordre que vous voulez, et seulement quand une
autre quête a besoin de l'outil.

| Quête | Ce que c'est | À quoi cela vous sert |
|---|---|---|
| [WSL](wsl.fr.md) | Un Linux dans Windows | Windows seulement : pour la [première soirée](../first-evening/README.fr.md) et tout ce qui est écrit pour un terminal Linux |
| [git](git.fr.md) | Copie un projet et retient chaque changement | À récupérer ce dossier et à envoyer vos propres changements |
| [Docker](docker.fr.md) | Lance un programme dans sa propre boîte, sans l'installer | À faire la [première soirée](../first-evening/README.fr.md) |
| [Java](java.fr.md) | Lance des programmes écrits en Java | À vérifier nos modèles du serveur avec TLA+ |
| [Python](python.fr.md) | Lance des programmes écrits en Python | À lancer les petits programmes d'aide de ce projet |

**Sous Windows, commencez par [WSL](wsl.fr.md).** Vous aurez ensuite un terminal Linux. Pour git,
Java et Python, suivez la partie pour Ubuntu, pour Docker la partie pour Windows. git, Java et
Python ont aussi une partie pour Windows sans WSL.

**Vous ne pouvez rien installer sur votre ordinateur ?** Promenez-vous sur le
[plan de la ville](https://freeunit.andypost.dev/town/). Il suffit d'un navigateur.

## Les mots

Un **terminal** est une fenêtre où l'on tape des commandes. Sous Windows, il s'appelle *Terminal*
ou *PowerShell*, sous macOS *Terminal*. Ouvrez-en un nouveau après chaque installation : une
ancienne fenêtre ne voit pas les nouveaux programmes.

`sudo` au début d'une commande veut dire « fais-le en tant qu'administrateur ». Il demande votre
mot de passe et n'affiche rien pendant que vous tapez. C'est normal.

## Ce qui a été essayé

| Système | git | Docker | Java | Python |
|---|---|---|---|---|
| Ubuntu 22.04, 24.04, 26.04 | oui | oui, sans l'étape de déconnexion | oui | oui |
| Debian, Fedora | non | non | non | non |
| macOS | non | non | non | non |
| Windows, WSL | non | non | non | non |
| Windows sans WSL | non | – | non | non |

« Oui » veut dire que l'installation et la tâche principale ont marché dans un conteneur x86-64
propre. « Non » veut dire que les étapes viennent de la documentation officielle de l'outil, lue
le 23 décembre 2026, et que personne ne les a encore suivies ici. Si vous le faites, dites-nous
dans les [Discussions](https://github.com/freeunitorg/freeunit/discussions) comment cela s'est
passé.
