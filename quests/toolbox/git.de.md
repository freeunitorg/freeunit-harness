# Quest: git

[English](git.md) · [Русский](git.ru.md) · [Español](git.es.md) · Deutsch · [Français](git.fr.md) · [Українська](git.uk.md)

[Alle Werkzeuge](README.de.md)

*Diese Übersetzung stammt von Claude, und noch niemand mit Deutsch als Muttersprache hat
sie gelesen. Wenn du einen Fehler siehst, sag es uns in den
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

git kopiert ein Projekt auf deinen Computer und merkt sich jede Änderung darin. In dieser
Quest installierst du es und holst genau diese Seite zu dir nach Hause.

## Vielleicht hast du es schon

```sh
git --version
```

Eine Zeile wie `git version 2.43.0` heißt ja: weiter zu [Probier es aus](#probier-es-aus).

## Installieren

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install git
```

**Fedora**

```sh
sudo dnf install git
```

**macOS.** Der Befehl öffnet ein Fenster, klick dort auf „Installieren“. Es dauert ein paar
Minuten.

```sh
xcode-select --install
```

**Windows ohne WSL.** Lade das Installationsprogramm von
[git-scm.com](https://git-scm.com/install/windows) herunter und behalte die vorgeschlagenen
Antworten bei. Oder tipp im Terminal:

```powershell
winget install --id Git.Git -e --source winget
```

Andere Systeme: [git-scm.com/install/linux](https://git-scm.com/install/linux).

## Probier es aus

Öffne ein neues Terminal.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
git log -3
```

Du siehst die letzten drei Änderungen dieses Projekts: wer sie gemacht hat, wann und warum.

**Fertig, wenn** `git log -3` drei Änderungen zeigt.

*Leichter:* `git --version` antwortet mit einer Nummer.
*Schwerer:* Ändere ein Wort in einer beliebigen Datei und finde deine Änderung mit `git diff`.
Den alten Stand holst du mit dem Namen der Datei zurück, zum Beispiel
`git restore README.md`.

## Wenn etwas schiefgeht

| Du siehst | Mach das |
|---|---|
| `command not found` oder `is not recognized` | Öffne ein neues Terminal. Wenn der Fehler bleibt, installier noch einmal. |
| `destination path ... already exists` | Du hast die Kopie schon: `cd freeunit-harness`. |
| Die Liste der Änderungen geht nicht zu | Drück `q`. |

**Weiter:** [Docker](docker.de.md), dann der [erste Abend](../first-evening/README.de.md). Den
Ordner hast du schon, also lass `git clone` dort aus.

*Schritte nach: [git-scm.com](https://git-scm.com/install/).*
