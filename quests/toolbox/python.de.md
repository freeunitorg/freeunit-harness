# Quest: Python

[English](python.md) · [Русский](python.ru.md) · [Español](python.es.md) · Deutsch · [Français](python.fr.md) · [Українська](python.uk.md)

[Alle Werkzeuge](README.de.md)

*Diese Übersetzung stammt von Claude, und noch niemand mit Deutsch als Muttersprache hat
sie gelesen. Wenn du einen Fehler siehst, sag es uns in den
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Die Hilfsprogramme dieses Projekts sind in Python geschrieben. In dieser Quest installierst du
es und wirst mit einem einzigen Befehl selbst zum Webserver.

## Vielleicht hast du es schon

Linux, WSL, macOS:

```sh
python3 --version
```

Windows ohne WSL:

```powershell
py --version
```

Du brauchst 3.9 oder höher. Wenn der Befehl `python` unter Windows nur den Microsoft Store
öffnet, ist das noch kein Python.

## Installieren

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install python3
```

**Fedora**

```sh
sudo dnf install python3
```

**macOS.** Wenn du die [git-Quest](git.de.md) gemacht hast, hast du schon ein Python von Apple,
und das reicht. Wenn du ein neueres willst, lade das Installationsprogramm von
[python.org](https://www.python.org/downloads/) herunter und behalte die vorgeschlagenen
Antworten bei. Öffne danach unter „Programme“ den Ordner *Python 3.x* und doppelklick auf
**Install Certificates.command**: Ohne das kann Python nichts herunterladen.

**Windows ohne WSL**

```powershell
winget install 9NQ7512CXL7T -e --accept-package-agreements
py install default
```

Die erste Zeile installiert den *Python install manager*, den offiziellen Helfer von python.org.
Die zweite holt Python selbst. Ohne `winget` bekommst du denselben Helfer auf
[python.org](https://www.python.org/downloads/).

## Probier es aus

Öffne ein neues Terminal.

```sh
mkdir my-page
cd my-page
echo "Hello, I am running" > index.html
python3 -m http.server 8000 --bind 127.0.0.1
```

Unter Windows ohne WSL beginnt die letzte Zeile mit `py` statt mit `python3`.

Öffne <http://localhost:8000/>. Deine Seite ist da, und das Terminal schreibt für jede Anfrage
eine Zeile. `--bind 127.0.0.1` bedeutet, dass nur dein eigener Computer sie sehen kann. Mit
Strg+C hältst du den Server an.

**Fertig, wenn** der Browser deine Wörter zeigt und das Terminal `"GET / HTTP/1.1" 200`.

*Leichter:* Die Version ist 3.9 oder höher.
*Schwerer:* Öffne eine Adresse, die es nicht gibt, etwa <http://localhost:8000/moon>, und finde
im Terminal die Zahl 404.

## Wenn etwas schiefgeht

| Du siehst | Mach das |
|---|---|
| `Address already in use` | Ein anderes Programm belegt Port 8000. Nimm 8001, im Befehl und in der Adresse. |
| `py` wird nicht erkannt, oder der Store geht auf | Öffne im Startmenü die *Aliase für die App-Ausführung* (*Manage app execution aliases*) und schalte die Python-Zeilen aus und wieder ein. Öffne ein neues Terminal. |
| Eine Liste von Dateien statt deiner Seite | Du hast den Server in einem anderen Ordner gestartet. Strg+C, `cd my-page`, noch einmal starten. |

**Weiter:** ein Server für die richtige Arbeit, am [ersten Abend](../first-evening/README.de.md).

*Schritte nach: [docs.python.org](https://docs.python.org/3/using/index.html).*
