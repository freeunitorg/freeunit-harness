# Dein Computer hilft mit

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · Deutsch · [Français](README.fr.md) · [Українська](README.uk.md)

*Diese Übersetzung stammt von Claude, und noch niemand mit Deutsch als Muttersprache hat
sie gelesen. Wenn du einen Fehler siehst, sag es uns in den
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Dein Computer kann FreeUnit richtig prüfen. Ein einziger Befehl schaut nach, was installiert ist,
und bietet dir passende Aufgaben an. Das ist ein erster Versuch mit vier Aufgaben.

Du brauchst git, um dieses Repository zu holen, Python 3.9 oder neuer und eines von beiden:
Java 11 oder neuer oder [Docker](https://docs.docker.com/get-started/get-docker/).

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness/quests/your-machine
./job
```

Unter Windows schreibst du `py job` statt `./job`. Der Befehl selbst antwortet bisher nur auf
Englisch.

## Die erste Aufgabe

```sh
./job run request-round-trip
```

FreeUnit gibt eine Anfrage an eine Anwendung weiter und bringt die Antwort zurück. Mehrere Programme
tun das gleichzeitig, und ihre Schritte können sich in Tausenden von Reihenfolgen mischen. Die
Aufgabe geht sie in einem kleinen Modell alle durch, 115.550 Zustände, und prüft, dass jede Anfrage
ihre Antwort genau einmal bekommt. Das Modell ist in
[TLA+](https://github.com/andypost/freeunit-model/tree/main/formal) geschrieben. Es ist ein Modell
des Codes, nicht der Code selbst.

Das dauert 10 bis 60 Sekunden. Der Befehl zeigt, was er tun wird, und fragt, bevor er anfängt.

## Drei weitere Aufgaben

- `./job run old-bug` prüft das Modell einer alten Version, in der ein echter Fehler steckt. Die
  Prüfung muss ihn finden. So siehst du, dass sie auch durchfallen lassen kann und nicht zu allem
  „in Ordnung“ sagt.
- `./job run three-requests` geht eine Million Zustände durch: drei Anfragen, ein Worker und ein
  Signal, das nicht verloren gehen darf. Das dauert 1 bis 5 Minuten.
- `./job run big-one` geht 19 Millionen Zustände durch: zwei Worker, zwei Anfragen und alle Timer.
  Das dauert 10 bis 40 Minuten und braucht 1,5 GB Arbeitsspeicher und ebenso viel auf der
  Festplatte. Außer uns hat es noch niemand laufen lassen, dein Ergebnis ist also etwas wert.

## Vergleich mit Freunden

Das Ergebnis ist eine kleine Datei in `results/`. Darin steht eine Prüfnummer: Dieselbe Aufgabe mit
demselben Ergebnis gibt auf jedem Computer dieselbe Nummer. Leg zwei Dateien nebeneinander:

```sh
./job compare mine.json yours.json
```

Die Nummer zeigt, dass zwei Ergebnisse gleich sind. Sie beweist nicht, wer die Arbeit gemacht hat:
Eine Datei kann jeder kopieren. Deshalb zählt ein Ergebnis erst, wenn eine andere Person es
wiederholt.

Wenn der Befehl `This is NOT the result we published` sagt (das ist nicht das Ergebnis, das wir
veröffentlicht haben), lass die Aufgabe noch einmal laufen. Wenn es dabei bleibt,
[sag uns Bescheid](https://github.com/freeunitorg/freeunit-harness/issues) und häng die Datei an.

## Was auf deinem Computer läuft

- Nur die Aufgaben aus [jobs.json](jobs.json). Jede nennt einen genauen Commit und die Prüfsummen
  ihrer Dateien. Eine Datei mit einer anderen Prüfsumme wird nicht benutzt.
- Mit Docker hat die Aufgabe kein Netz und sieht nur ihre eigenen Dateien.
- Mit Java ist es ein normales Programm mit deinen Rechten, ohne Container. Wenn du beides hast und
  Docker benutzen willst, häng `--with docker` an.
- Eine Aufgabe hat eine Grenze für Zeit und Speicher. Normalerweise nimmt sie die Hälfte der
  Prozessor-Threads, mit `--threads 1` weniger.
- `Ctrl+C` (Strg+C) hält sie an.
- Es wird nichts verschickt. In der Ergebnisdatei stehen das System, der Prozessortyp und die Zeit,
  aber kein Name.

Wenn du alles entfernen willst, lösch die Ordner `cache` und `results`. Das Java-Image bleibt in
Docker, bis du es mit `docker image rm` entfernst.
