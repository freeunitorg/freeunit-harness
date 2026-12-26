# Quête : git

[English](git.md) · [Русский](git.ru.md) · [Español](git.es.md) · [Deutsch](git.de.md) · Français · [Українська](git.uk.md)

[Tous les outils](README.fr.md)

*Cette traduction a été faite par Claude, et aucune personne de langue maternelle française
ne l'a encore relue. Si vous voyez une erreur, dites-le-nous dans les
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

git copie un projet sur votre ordinateur et retient chaque changement qu'on y fait. Dans cette
quête, vous l'installez et vous ramenez chez vous cette page même.

## Vous l'avez peut-être déjà

```sh
git --version
```

Une ligne comme `git version 2.43.0` veut dire oui : passez à [Essayez](#essayez).

## Installer

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install git
```

**Fedora**

```sh
sudo dnf install git
```

**macOS.** Cette commande ouvre une fenêtre, cliquez-y sur Installer. Cela prend quelques minutes.

```sh
xcode-select --install
```

**Windows sans WSL.** Téléchargez l'installateur sur
[git-scm.com](https://git-scm.com/install/windows) et gardez les réponses proposées. Ou tapez dans
le terminal :

```powershell
winget install --id Git.Git -e --source winget
```

Autres systèmes : [git-scm.com/install/linux](https://git-scm.com/install/linux).

## Essayez

Ouvrez un nouveau terminal.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
git log -3
```

Vous voyez les trois derniers changements de ce projet : qui les a faits, quand et pourquoi.

**C'est fini quand** `git log -3` affiche trois changements.

*Plus facile :* `git --version` répond par un numéro.
*Plus difficile :* changez un mot dans n'importe quel fichier, puis retrouvez votre changement avec
`git diff`. Remettez le fichier comme avant en donnant son nom, par exemple
`git restore README.md`.

## Si quelque chose ne va pas

| Vous voyez | Faites ceci |
|---|---|
| `command not found` ou `is not recognized` | Ouvrez un nouveau terminal. Si l'erreur reste, réinstallez. |
| `destination path ... already exists` | Vous avez déjà la copie : `cd freeunit-harness`. |
| La liste des changements ne se ferme pas | Appuyez sur `q`. |

**Ensuite :** [Docker](docker.fr.md), puis la [première soirée](../first-evening/README.fr.md). Vous
avez déjà le dossier, sautez donc `git clone` là-bas.

*Étapes tirées de : [git-scm.com](https://git-scm.com/install/).*
