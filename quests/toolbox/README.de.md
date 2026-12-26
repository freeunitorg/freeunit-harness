# Werkzeugkiste: hol dir die Werkzeuge auf deinen Computer

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · Deutsch · [Français](README.fr.md) · [Українська](README.uk.md)

*Diese Übersetzung stammt von Claude, und noch niemand mit Deutsch als Muttersprache hat
sie gelesen. Wenn du einen Fehler siehst, sag es uns in den
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Kurze Quests, eine für jedes Werkzeug. Jede installiert ein Werkzeug, zeigt, dass es
funktioniert, und gibt dir etwas Kleines, das du damit machen kannst. Die Reihenfolge ist
egal, und du brauchst sie erst, wenn eine andere Quest das Werkzeug verlangt.

| Quest | Was es ist | Wofür du es brauchst |
|---|---|---|
| [WSL](wsl.de.md) | Ein Linux in Windows | Nur unter Windows: für den [ersten Abend](../first-evening/README.de.md) und alles, was für ein Linux-Terminal geschrieben ist |
| [git](git.de.md) | Kopiert ein Projekt und merkt sich jede Änderung | Um diesen Ordner zu holen und eigene Änderungen zu schicken |
| [Docker](docker.de.md) | Startet ein Programm in einer eigenen Kiste, ohne es zu installieren | Für den [ersten Abend](../first-evening/README.de.md) |
| [Java](java.de.md) | Startet Programme, die in Java geschrieben sind | Um unsere Modelle des Servers mit TLA+ zu prüfen |
| [Python](python.de.md) | Startet Programme, die in Python geschrieben sind | Für die Hilfsprogramme dieses Projekts |

**Unter Windows fängst du mit [WSL](wsl.de.md) an.** Danach hast du ein Linux-Terminal. Bei
git, Java und Python folgst du dem Teil für Ubuntu, bei Docker dem Teil für Windows. git, Java
und Python haben auch einen Teil für Windows ohne WSL.

**Du darfst auf deinem Computer nichts installieren?** Mach einen Spaziergang über den
[Stadtplan](https://freeunit.andypost.dev/town/). Dafür brauchst du nur einen
Browser.

## Wörter

Ein **Terminal** ist ein Fenster, in das man Befehle eintippt. Unter Windows heißt es
*Terminal* oder *PowerShell*, unter macOS *Terminal*. Öffne nach jeder Installation ein neues:
Ein altes Fenster sieht neue Programme nicht.

`sudo` am Anfang eines Befehls bedeutet: „Mach das als Administrator“. Es fragt nach deinem
Passwort und zeigt beim Tippen nichts an. Das ist normal.

## Was ausprobiert wurde

| System | git | Docker | Java | Python |
|---|---|---|---|---|
| Ubuntu 22.04, 24.04, 26.04 | ja | ja, ohne das Abmelden | ja | ja |
| Debian, Fedora | nein | nein | nein | nein |
| macOS | nein | nein | nein | nein |
| Windows, WSL | nein | nein | nein | nein |
| Windows ohne WSL | nein | – | nein | nein |

„Ja“ heißt: Die Installation und die Hauptaufgabe liefen in einem sauberen x86-64-Container.
„Nein“ heißt: Die Schritte stammen aus der offiziellen Dokumentation des Werkzeugs, gelesen
am 23.12.2026, und bei uns ist sie noch niemand durchgegangen. Wenn du es tust, erzähl uns in den
[Discussions](https://github.com/freeunitorg/freeunit/discussions), wie es lief.
