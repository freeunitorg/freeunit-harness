# Quest: git

English · [Русский](git.ru.md) · [Español](git.es.md) · [Deutsch](git.de.md) · [Français](git.fr.md) · [Українська](git.uk.md)

[All tools](README.md)

git copies a project to your computer and remembers every change in it. In this quest you
install it and bring this very page home.

## Maybe you have it already

```sh
git --version
```

A line such as `git version 2.43.0` means yes: go to [Try it](#try-it).

## Install

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install git
```

**Fedora**

```sh
sudo dnf install git
```

**macOS.** This opens a window, press Install there. It takes a few minutes.

```sh
xcode-select --install
```

**Windows without WSL.** Download the installer from
[git-scm.com](https://git-scm.com/install/windows) and keep the suggested answers. Or type
in the terminal:

```powershell
winget install --id Git.Git -e --source winget
```

Other systems: [git-scm.com/install/linux](https://git-scm.com/install/linux).

## Try it

Open a new terminal.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
git log -3
```

You see the last three changes of this project: who made them, when and why.

**Done when** `git log -3` shows three changes.

*Easier:* `git --version` answers with a number.
*Harder:* change a word in any file, then find your change with `git diff`. Put the file
back with its name, for example `git restore README.md`.

## If something goes wrong

| You see | Do this |
|---|---|
| `command not found` or `is not recognized` | Open a new terminal. If it stays, install again. |
| `destination path ... already exists` | You have the copy already: `cd freeunit-harness`. |
| The list of changes does not close | Press `q`. |

**Next:** [Docker](docker.md), then the [first evening](../first-evening/README.md). You have
the folder already, so skip `git clone` there.

*Steps from: [git-scm.com](https://git-scm.com/install/).*
