# Misión: git

[English](git.md) · [Русский](git.ru.md) · Español · [Deutsch](git.de.md) · [Français](git.fr.md) · [Українська](git.uk.md)

[Todas las herramientas](README.es.md)

*Esta traducción la ha hecho Claude y todavía no la ha leído ninguna persona que tenga el
español como lengua materna. Si ves un error, cuéntanoslo en
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

git copia un proyecto en tu ordenador y recuerda cada cambio que hay en él. En esta misión lo
instalas y te traes a casa esta misma página.

## Quizá ya lo tienes

```sh
git --version
```

Una línea como `git version 2.43.0` significa que sí: pasa a [Pruébalo](#pruébalo).

## Instalar

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install git
```

**Fedora**

```sh
sudo dnf install git
```

**macOS.** Esto abre una ventana, pulsa allí Instalar. Tarda unos minutos.

```sh
xcode-select --install
```

**Windows sin WSL.** Descarga el instalador de
[git-scm.com](https://git-scm.com/install/windows) y deja las respuestas propuestas. O escribe en
el terminal:

```powershell
winget install --id Git.Git -e --source winget
```

Otros sistemas: [git-scm.com/install/linux](https://git-scm.com/install/linux).

## Pruébalo

Abre un terminal nuevo.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
git log -3
```

Verás los tres últimos cambios de este proyecto: quién los hizo, cuándo y por qué.

**Está hecha cuando** `git log -3` muestra tres cambios.

*Más fácil:* `git --version` responde con un número.
*Más difícil:* cambia una palabra en cualquier archivo y encuentra tu cambio con `git diff`.
Devuelve el archivo a su estado con su nombre, por ejemplo `git restore README.md`.

## Si algo sale mal

| Ves | Haz esto |
|---|---|
| `command not found` o `is not recognized` | Abre un terminal nuevo. Si sigue igual, instala otra vez. |
| `destination path ... already exists` | Ya tienes la copia: `cd freeunit-harness`. |
| La lista de cambios no se cierra | Pulsa `q`. |

**Siguiente:** [Docker](docker.es.md) y después la [primera noche](../first-evening/README.es.md). Ya
tienes la carpeta, así que allí sáltate `git clone`.

*Pasos tomados de: [git-scm.com](https://git-scm.com/install/).*
