# Quest: Java

[English](java.md) · [Русский](java.ru.md) · [Español](java.es.md) · Deutsch · [Français](java.fr.md) · [Українська](java.uk.md)

[Alle Werkzeuge](README.de.md)

*Diese Übersetzung stammt von Claude, und noch niemand mit Deutsch als Muttersprache hat
sie gelesen. Wenn du einen Fehler siehst, sag es uns in den
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Einige unserer Werkzeuge sind in Java geschrieben. Das spannendste ist TLA+: Es nimmt ein
kleines Modell des Servers und probiert jede Reihenfolge aus, in der die Dinge passieren können.
In dieser Quest installierst du Java und startest ein Programm aus einer einzigen Zeile.

## Vielleicht hast du es schon

```sh
java -version
```

Du brauchst eine Nummer ab 11, zum Beispiel `openjdk version "21.0.13"`. Ein altes Java sagt
`1.8`, das ist Version 8: Installier ein neueres. Auf einem Mac ohne Java gibt es den Befehl
trotzdem, aber er antwortet `Unable to locate a Java Runtime`.

## Installieren

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install default-jdk-headless
```

**Fedora**

```sh
sudo dnf install java-latest-openjdk-devel
```

**macOS und Windows ohne WSL.** Öffne
[adoptium.net](https://adoptium.net/temurin/releases) und wähle dein System, Version 25 und
*JDK*. Für einen Mac mit M-Chip nimmst du *aarch64*, für einen Intel-Mac und die meisten
Windows-Computer *x64*. Lade für macOS die `.pkg`-Datei oder für Windows die `.msi`-Datei herunter, öffne sie und
behalte die vorgeschlagenen Antworten bei. *Temurin* ist auf dieser Seite der Name des
kostenlosen Java.

## Probier es aus

Öffne ein neues Terminal. Leg eine Datei an: Tipp `nano Hello.java`, unter Windows ohne WSL
`notepad Hello.java`. Füg diesen Text ein und speichere ihn. In nano geht das mit Strg+O, Enter,
Strg+X.

```java
class Hello { public static void main(String[] a) { System.out.println("Hello, I am running on Java " + Runtime.version().feature()); } }
```

Starte sie im selben Terminal:

```sh
java Hello.java
```

**Fertig, wenn** das Programm mit seiner Java-Version antwortet, 11 oder höher.

*Leichter:* `java -version` zeigt eine Nummer ab 11.
*Schwerer:* Bring das Programm dazu, von 1 bis 10 zu zählen.

## Wenn etwas schiefgeht

| Du siehst | Mach das |
|---|---|
| `command not found` oder `is not recognized` | Öffne ein neues Terminal. Unter Windows startest du das Installationsprogramm noch einmal und prüfst, ob *Add to PATH* eingeschaltet ist. |
| Immer noch die alte Version | Zwei Javas leben nebeneinander. Ubuntu, Debian: `sudo update-alternatives --config java`. Windows, macOS: Entfern das alte. |
| `error: file not found: Hello.java` | Du bist in einem anderen Ordner, oder der Editor hat `Hello.java.txt` gespeichert. |

*Schritte nach: [adoptium.net](https://adoptium.net/installation/). Die Linux-Pakete sind die der
Distributionen.*
