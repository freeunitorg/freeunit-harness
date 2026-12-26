# Quest: WSL, ein Linux in Windows

[English](wsl.md) · [Русский](wsl.ru.md) · [Español](wsl.es.md) · Deutsch · [Français](wsl.fr.md) · [Українська](wsl.uk.md)

[Alle Werkzeuge](README.de.md)

*Diese Übersetzung stammt von Claude, und noch niemand mit Deutsch als Muttersprache hat
sie gelesen. Wenn du einen Fehler siehst, sag es uns in den
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Die meisten Server der Welt laufen unter Linux, FreeUnit auch. WSL gibt dir ein echtes Linux in
einem Fenster deines Windows. Dein Windows bleibt, wie es ist. Diese Quest ist nur für Windows.

## Vielleicht hast du es schon

In der PowerShell:

```powershell
wsl --list --verbose
```

Eine Zeile mit `Ubuntu` und einer `2` in der Spalte `VERSION` heißt ja: weiter zu
[Probier es aus](#probier-es-aus).

## Installieren

Du brauchst Windows 11 oder Windows 10 ab Version 2004. Docker Desktop, falls du es später
willst, verlangt ein neueres: Windows 11 23H2 oder Windows 10 22H2.

1. Öffne das Startmenü, tipp `PowerShell` und wähle **Als Administrator ausführen**.
2. Tipp:

   ```powershell
   wsl --install
   ```

3. Starte den Computer neu.
4. Öffne **Ubuntu** aus dem Startmenü. Es fragt nach einem neuen Benutzernamen und einem
   Passwort. Diesen Benutzer gibt es nur im Linux, mit deinem Windows-Passwort hat er nichts zu
   tun. Beim Tippen des Passworts siehst du nichts. Das ist normal. Merk es dir: `sudo` wird
   danach fragen.

## Probier es aus

Im Ubuntu-Fenster:

```sh
cat /etc/os-release
cd ~
pwd
```

Der erste Befehl sagt, welches Linux das ist. Der letzte zeigt deinen Heimatordner, etwa
`/home/anna`. Heb deine Projekte dort auf: Unter `/mnt/c`, der Festplatte von Windows, geht die
Arbeit langsamer.

**Fertig, wenn** `wsl --list --verbose` in der PowerShell Ubuntu mit Version 2 zeigt und Ubuntu
dir seinen Namen nennt.

*Leichter:* Das Ubuntu-Fenster geht auf.
*Schwerer:* Tipp in Ubuntu `explorer.exe .` und sieh deinen Linux-Ordner in einem
Windows-Fenster.

## Wenn etwas schiefgeht

| Du siehst | Mach das |
|---|---|
| Fehler `0x80370102` oder etwas über Virtualisierung | Schalte die Virtualisierung im BIOS oder UEFI des Computers ein. Die Einstellung heißt nicht überall gleich: *VT-x*, *SVM*, *Virtualization*. |
| Den Hilfetext von `wsl` statt einer Installation | WSL ist da, aber kein Linux: `wsl --install -d Ubuntu`. |
| Version `1` | `wsl --set-version Ubuntu 2` |
| Du hast das Linux-Passwort vergessen | In der PowerShell: `wsl -u root`, dann `passwd` und dein Linux-Benutzername. |

**Weiter:** [git](git.de.md), der Teil für Ubuntu.

*Schritte nach: [learn.microsoft.com](https://learn.microsoft.com/en-us/windows/wsl/install).*
