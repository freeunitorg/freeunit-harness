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

**Auf deinem Computer.** Du brauchst git und [Docker](https://docs.docker.com/get-started/get-docker/),
unter Linux, macOS oder WSL in Windows. Wenn etwas fehlt, gibt es in der
[Werkzeugkiste](../toolbox/README.de.md) eine kurze Quest für jedes Werkzeug.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
```

Geh dann in den Ordner für diesen Abend. Tipp das im selben Terminal ein und drück Enter:

```sh
cd quests/first-evening
```

**In einem Container.** Wenn du nur Docker hast, auf einem Laptop, einem Server oder in einer
Cloud: Der Server und die Dateien der Quests 2 und 3 passen in ein einziges Image. Es ist noch
nicht veröffentlicht, also bau es aus diesem Ordner:

```sh
docker build -t freeunit-evening .
docker run -d --name evening -p 127.0.0.1:8080:8080 freeunit-evening
```

Öffne <http://localhost:8080/>. Probier dann Quest 3 und schick eine kaputte Datei:

```sh
docker exec evening ./evening apply configs/broken-1.json
```

FreeUnit lehnt sie ab und nennt die Zeile. Genau so soll es sein. Wenn du fertig bist, halt den
Container an und entfern ihn:

```sh
docker rm -f evening
```

Wenn du in den Quests 2 und 3 deine Seite und die Einstellungen bearbeiten willst, nimm
`./evening start` wie weiter unten: Damit sieht FreeUnit die Dateien aus diesem Ordner.

**Nur ein Browser?** Mach das Aufwärmen und Quest 1. Die Quests 2 und 3 starten einen echten
Server, und der braucht einen Computer mit Docker.

## Zum Aufwärmen, wenn du magst

Die [Stadtkarte](https://freeunit.andypost.dev/town/) ist ein kurzer
Spaziergang im Browser: Die Teile von FreeUnit sind Orte und Bewohner einer Stadt. Du
brauchst nichts dafür, und du kannst ihn auslassen. Der Spaziergang hält an der 3D-Karte
mit derselben Aufgabe wie in Quest 1. Hast du sie dort schon gelöst, fang hier mit [Quest
2](#quest-2-den-server-starten) an.

## Quest 1. Einer Anfrage folgen

Öffne die [3D-Karte von FreeUnit](https://freeunit.andypost.dev/town/freeunit-3d/) und
sieh dir das Szenario **Anfrage** an. Es beginnt von selbst und wiederholt sich; der Knopf
**Anfrage** unten startet es neu, und **Pause** hält es an. Jede Wolke ist ein Teil des Servers, und
die Funken dazwischen sind Nachrichten. Der Text unten sagt, was gerade passiert.

Achte auf zwei Dinge: wohin die Anfrage geht, wenn eine Anwendung arbeiten muss, und wohin
sie geht, wenn die Antwort nur eine Datei ist.

**Fertig, wenn** du den Weg einer Anfrage in drei Sätzen erzählen kannst, mit
deinen eigenen Worten.

*Leichter:* Zeig in der richtigen Reihenfolge auf die Wolken.
*Schwerer:* Finde die Stelle, an der eine Anfrage wartet, bis sie an der Reihe ist.

## Quest 2. Den Server starten

```sh
./evening start
```

Beim ersten Mal lädt Docker FreeUnit herunter. Am Ende siehst du `FreeUnit is running` und
eine Adresse. Öffne <http://localhost:8080/>.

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
weil der Server die letzten guten Einstellungen behält. Öffne
`configs/broken-1.json` im Editor und sieh dir die Zeile aus der Meldung und die Zeilen darüber an:
Der Fehler steckt oft ein wenig früher. Reparier ihn, speichere die Datei und führ denselben Befehl
wieder aus, bis die Antwort `Reconfiguration done.` lautet.

**Die zweite.** Mach dasselbe mit `configs/broken-2.json`. Jetzt nennt die Meldung keine
Zeile, sondern eine Stelle in den Einstellungen. Such dasselbe Wort in der Datei.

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
| `Docker does not answer` | Starte Docker und warte eine Minute. |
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
