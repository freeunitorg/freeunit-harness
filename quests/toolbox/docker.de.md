# Quest: Docker

[English](docker.md) · [Русский](docker.ru.md) · [Español](docker.es.md) · Deutsch · [Français](docker.fr.md) · [Українська](docker.uk.md)

[Alle Werkzeuge](README.de.md)

*Diese Übersetzung stammt von Claude, und noch niemand mit Deutsch als Muttersprache hat
sie gelesen. Wenn du einen Fehler siehst, sag es uns in den
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Docker startet ein Programm in einer eigenen Kiste, einem Container. Das Programm selbst
installierst du nicht, und wenn du die Kiste wegwirfst, bleibt nichts davon übrig. In dieser
Quest startest du deinen ersten Container.

## Vielleicht hast du es schon

```sh
docker info
```

Eine lange Liste mit einer Zeile `Server Version` heißt ja: weiter zu
[Probier es aus](#probier-es-aus). Ein Fehler, in dem das Wort *daemon* steht, heißt: Docker ist
installiert, schläft aber. Siehe [Docker antwortet nicht](#docker-antwortet-nicht).

## Installieren

**Windows.** Du brauchst 8 GB Arbeitsspeicher (RAM). Mach zuerst die [WSL-Quest](wsl.de.md).
Wenn du WSL schon vorher hattest, tipp in der PowerShell `wsl --update`. Dann:

1. Lade [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
   herunter und starte das Installationsprogramm. Lass WSL 2 ausgewählt.
2. Starte Docker Desktop und nimm die Vereinbarung an.
3. Öffne **Settings > Resources > WSL Integration**, prüf, ob Ubuntu eingeschaltet ist, und
   wähle **Apply**.
4. Installier nichts in Ubuntu, das hat Docker Desktop schon erledigt. Öffne das
   Ubuntu-Terminal und geh weiter zu [Probier es aus](#probier-es-aus).

Windows Home startet nur Linux-Container. Andere brauchen unsere Quests nicht.

**macOS**

1. Lade [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/) herunter.
   Wähle *Apple silicon* für einen Mac mit M-Chip und *Intel* für einen älteren. Welchen du
   hast, steht im Apple-Menü unter *Über diesen Mac*.
2. Öffne `Docker.dmg` und zieh Docker in den Ordner „Programme“.
3. Starte Docker aus dem Ordner „Programme“ und nimm die Vereinbarung an.

Docker Desktop läuft auf den drei neuesten Versionen von macOS.

Für dich zu Hause ist Docker Desktop kostenlos. Behörden und Firmen mit mehr als 250
Beschäftigten oder mehr als 10 Millionen Dollar Umsatz im Jahr müssen dafür bezahlen.

**Ubuntu** (nicht in WSL, dort erledigt das Docker Desktop für dich)

Wenn du Docker früher aus den Paketen von Ubuntu installiert hast (`docker.io`), entfern sie
zuerst, wie es [die Docker-Seite](https://docs.docker.com/engine/install/ubuntu/#uninstall-old-versions)
beschreibt.

```sh
sudo apt update
sudo apt install ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${UBUNTU_CODENAME:-$VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt update
sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Erlaube danach deinem Benutzer, mit Docker zu sprechen, melde dich ab und wieder an:

```sh
sudo usermod -aG docker $USER
```

Du solltest wissen, was du hier tust: Wer in der Gruppe `docker` ist, hat auf diesem Computer
die Macht des Administrators. Mach das auf deinem eigenen Rechner, nicht auf einem, den du mit
anderen teilst.

**Debian, Fedora und andere:** Folge der Seite für dein System in der
[Docker-Dokumentation](https://docs.docker.com/engine/install/) und nimm dann deinen Benutzer
wie oben in die Gruppe auf.

## Probier es aus

```sh
docker run --rm hello-world
```

Docker lädt ein winziges Programm herunter, startet es in einer Kiste, und das Programm schreibt
`Hello from Docker!`. `--rm` wirft die Kiste am Ende weg.

**Fertig, wenn** du `Hello from Docker!` siehst.

*Leichter:* `docker info` zeigt eine `Server Version`.
*Schwerer:* `docker run --rm -it ubuntu bash` bringt dich in ein anderes Linux. Sieh dich mit
`ls /` um und geh mit `exit` wieder hinaus.

## Docker antwortet nicht

| Du siehst | Mach das |
|---|---|
| `failed to connect to the docker API` oder `Cannot connect to the Docker daemon` | Windows, macOS: Starte Docker Desktop und warte eine Minute. Linux: `sudo systemctl start docker`. |
| `permission denied` mit `docker.sock` | Melde dich nach `usermod` ab und wieder an. |
| `command not found` in Ubuntu unter Windows | Docker Desktop, **Settings > Resources > WSL Integration**, schalte Ubuntu ein. |
| Docker Desktop meldet, dass die Virtualisierung aus ist | Schalte sie im BIOS oder UEFI des Computers ein. Die Einstellung heißt nicht überall gleich: *VT-x*, *SVM*, *Virtualization*. |

**Weiter:** der [erste Abend](../first-evening/README.de.md). Geh in seinen Ordner, wie es unter
[Wo du es machst](../first-evening/README.de.md#wo-du-es-machst) steht, und fang dann mit
Quest 2 an.

*Schritte nach: [docs.docker.com](https://docs.docker.com/get-started/get-docker/).*
