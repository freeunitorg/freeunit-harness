# Der erste Abend: ein Blick in den Server

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · Deutsch · [Français](README.fr.md) · [Українська](README.uk.md)

*Diese Übersetzung stammt von Claude, und noch niemand mit Deutsch als Muttersprache hat
sie gelesen. Wenn du einen Fehler siehst, [sag uns Bescheid](#sag-uns-bescheid).*

Drei kurze Quests für alle, die noch nie in einen Server hineingeschaut haben. Du
verfolgst den Weg einer Anfrage, startest FreeUnit mit deiner eigenen Seite, machst dann
seine Einstellungen kaputt und reparierst sie. Du musst nicht programmieren können und
brauchst kein KI-Modell.

FreeUnit ist ein Fork von NGINX Unit, den die Community pflegt. Es ist ein Server: ein
Programm, das auf Anfragen wartet und sie mit einer Seite, einer Datei oder dem Ergebnis
einer Anwendung beantwortet.

Das ist eine neue, erste Fassung. Wenn du nicht weiterkommst, hilft es uns, davon zu
erfahren: siehe [Sag uns Bescheid](#sag-uns-bescheid).

## Wo du es machst

**Im Browser.** Du brauchst ein GitHub-Konto.

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/freeunitorg/freeunit-harness?quickstart=1)

GitHub öffnet einen Editor mit einem Terminal, einem Fenster, in das man Befehle eintippt.
Der erste Start dauert ein paar Minuten. Codespaces hat ein
[kostenloses Monatskontingent](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces).
Stopp oder lösch den Codespace, wenn du fertig bist, damit er es nicht verbraucht.

**Auf deinem Computer.** Du brauchst git und [Docker](https://docs.docker.com/get-started/get-docker/),
unter Linux, macOS oder WSL in Windows.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
```

In beiden Fällen gehst du in den Ordner für diesen Abend:

```sh
cd quests/first-evening
```

## Zum Aufwärmen, wenn du magst

Die [Stadtkarte](https://claude.ai/artifact/SsctSW2zTyuQwVaiyrH7az) ist ein kurzer
Spaziergang im Browser: Die Teile von FreeUnit sind Orte und Bewohner einer Stadt. Du
brauchst nichts dafür, und du kannst ihn auslassen. Der Spaziergang hält an der 3D-Karte
mit derselben Aufgabe wie in Quest 1. Hast du sie dort schon gelöst, fang hier mit [Quest
2](#quest-2-den-server-starten) an.

## Quest 1. Einer Anfrage folgen

Öffne die [3D-Karte von FreeUnit](https://claude.ai/artifact/6439ppbEhypfMdUKHPXBbW) und
spiel das Szenario **Anfrage** ab. Jede Wolke ist ein Teil des Servers, und die Funken
dazwischen sind Nachrichten.

Achte auf zwei Dinge: wohin die Anfrage geht, wenn eine Anwendung arbeiten muss, und wohin
sie geht, wenn die Antwort nur eine Datei ist.

**Fertig, wenn** du den Weg einer Anfrage in drei Sätzen erzählen kannst, ohne nachzusehen.

*Leichter:* Zeig in der richtigen Reihenfolge auf die Wolken.
*Schwerer:* Finde die Stelle, an der eine Anfrage wartet, bis sie an der Reihe ist.

## Quest 2. Den Server starten

```sh
./evening start
```

Beim ersten Mal lädt Docker FreeUnit herunter. Am Ende siehst du `FreeUnit is running` und
eine Adresse. Öffne <http://localhost:8080/>. In Codespaces öffnest du den Tab **Ports** und
wählst die Adresse von Port 8080.

Du siehst „Hello, I am running“. Öffne jetzt `page/index.html` im Editor, ändere die Wörter,
speichere die Datei und lade die Seite neu.

Das ist der kurze Weg aus Quest 1: Der Router nimmt deine Datei und schickt sie los. Eine
Anwendung arbeitet hier nicht.

**Fertig, wenn** der Browser deine eigenen Wörter zeigt.

*Leichter:* Ändere nur die Überschrift.
*Schwerer:* Leg eine zweite Datei an, `page/about.html`, und öffne sie im Browser.

## Quest 3. Kaputt machen und reparieren

FreeUnit nimmt seine Einstellungen aus einer Datei. Sieh dir `configs/start.json` an:
`listeners` sagt, wo der Server wartet, und `routes` sagt, was er mit einer Anfrage macht.
Drei Kopien dieser Datei sind kaputt, jede auf ihre Art.

**Die erste.**

```sh
./evening apply configs/broken-1.json
```

FreeUnit lehnt die Datei ab und nennt dir die Zeile. Lade deine Seite neu: Sie geht noch,
weil der Server die letzten guten Einstellungen behält. Reparier die Datei und wende sie
wieder an, bis die Antwort `Reconfiguration done.` lautet.

**Die zweite.** Mach dasselbe mit `configs/broken-2.json`. Jetzt nennt die Meldung keine
Zeile, sondern eine Stelle in den Einstellungen.

**Die dritte.** Wende `configs/broken-3.json` an. FreeUnit nimmt sie an, aber die Seite ist
weg. Der Form nach sind die Einstellungen richtig, und trotzdem stimmen sie nicht.
Vergleich die Datei mit `configs/start.json` und finde den Unterschied.

**Fertig, wenn** alle drei Dateien repariert sind und die Seite wieder da ist.

*Seit zehn Minuten kein Fortschritt?* `./evening apply configs/start.json` bringt die Seite
zurück, und die [Antworten](#antworten) stehen weiter unten.
*Schwerer:* Mach die Datei auf eine vierte Art kaputt und rate die Meldung, bevor du sie siehst.

Wenn du fertig bist:

```sh
./evening stop
```

## Sag uns Bescheid

Schreib in den [Discussions](https://github.com/freeunitorg/freeunit/discussions), an welchem
Schritt du hängen geblieben bist und was du gesehen hast. „Dieses Wort habe ich nicht
verstanden“ ist ein guter Bericht. „Alles hat geklappt“ hilft uns auch.

## Wenn etwas schiefgeht

| Du siehst | Mach das |
|---|---|
| `Docker does not answer` | Starte Docker und warte eine Minute. In einem neuen Codespace wartest du, bis die Einrichtung fertig ist. |
| `port is already allocated` oder `address already in use` | Ein anderes Programm belegt Port 8080. Nimm einen anderen: `PORT=8081 ./evening start`, und öffne diesen Port. |
| `FreeUnit is already running` | `./evening stop`, dann noch einmal starten. |
| Die Seite hat sich nicht geändert | Speichere die Datei und lade die Seite neu. |

## Antworten

<details>
<summary>Antworten zu Quest 3 zeigen</summary>

1. `broken-1.json`: Nach der `}`, die `listeners` schließt, fehlt ein Komma. FreeUnit nennt
   Zeile 8, wo es das nächste Wort gefunden hat. Das Komma gehört davor, in Zeile 6.
2. `broken-2.json`: `"pass": "roads"` führt nirgendwohin. Der Abschnitt heißt `routes`.
3. `broken-3.json`: Der Ordner heißt `/www/page`, nicht `/www/pages`. FreeUnit prüft nicht,
   ob es den Ordner gibt, deshalb erfährst du es erst durch die 404-Seite.

</details>
