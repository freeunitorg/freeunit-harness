# Toolbox: put the tools on your computer

English · [Русский](README.ru.md) · [Español](README.es.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Українська](README.uk.md)

Short quests, one for each tool. Each one installs a tool, proves that it works, and
gives you something small to do with it. Take them in any order, and only when another
quest needs the tool.

| Quest | What it is | You need it for |
|---|---|---|
| [WSL](wsl.md) | A Linux inside Windows | Windows only: [First evening](../first-evening/README.md) and everything written for a Linux terminal |
| [git](git.md) | Copies a project and remembers every change | Getting this folder, sending your own changes |
| [Docker](docker.md) | Runs a program in its own box, without installing it | [First evening](../first-evening/README.md) |
| [Java](java.md) | Runs programs written in Java | Checking our models of the server with TLA+ |
| [Python](python.md) | Runs programs written in Python | The helper programs of this project |

**On Windows, start with [WSL](wsl.md).** After it you have a Linux terminal. For git,
Java and Python follow the part for Ubuntu, for Docker the part for Windows. git, Java and
Python also have a part for Windows without WSL.

**Nothing may be installed on your computer?** Take a walk on the
[city map](https://freeunit.andypost.dev/town/). It needs only a browser.

## Words

A **terminal** is a window where you type commands. On Windows it is called *Terminal* or
*PowerShell*, on macOS *Terminal*. Open a new one after each installation: an old window
does not see new programs.

`sudo` at the start of a command means "do it as the administrator". It asks for your
password and shows nothing while you type. That is normal.

## What has been tried

| System | git | Docker | Java | Python |
|---|---|---|---|---|
| Ubuntu 22.04, 24.04, 26.04 | yes | yes, without the log-out step | yes | yes |
| Debian, Fedora | no | no | no | no |
| macOS | no | no | no | no |
| Windows, WSL | no | no | no | no |
| Windows without WSL | no | – | no | no |

"Yes" means: the installation and the main task ran in a clean x86-64 container. "No"
means: the steps come from the official documentation of the tool, read on
2026-12-23, and nobody has walked through them here yet. If you do, tell us in
[Discussions](https://github.com/freeunitorg/freeunit/discussions) how it went.
