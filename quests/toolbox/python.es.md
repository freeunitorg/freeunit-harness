# Misión: Python

[English](python.md) · [Русский](python.ru.md) · Español · [Deutsch](python.de.md) · [Français](python.fr.md) · [Українська](python.uk.md)

[Todas las herramientas](README.es.md)

*Esta traducción la ha hecho Claude y todavía no la ha leído ninguna persona que tenga el
español como lengua materna. Si ves un error, cuéntanoslo en
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Los programas auxiliares de este proyecto están escritos en Python. En esta misión lo instalas y,
con un solo comando, te conviertes en un servidor web.

## Quizá ya lo tienes

Linux, WSL, macOS:

```sh
python3 --version
```

Windows sin WSL:

```powershell
py --version
```

Necesitas 3.9 o más. En Windows, un comando `python` que solo abre la Microsoft Store todavía no
es Python.

## Instalar

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install python3
```

**Fedora**

```sh
sudo dnf install python3
```

**macOS.** Si hiciste la [misión de git](git.es.md), ya tienes un Python de Apple, y es
suficiente. Si quieres uno más nuevo, descarga el instalador de
[python.org](https://www.python.org/downloads/) y deja las respuestas propuestas. Después
abre en Aplicaciones la carpeta *Python 3.x* y haz doble clic en **Install Certificates.command**:
sin eso, Python no puede descargar nada.

**Windows sin WSL**

```powershell
winget install 9NQ7512CXL7T -e --accept-package-agreements
py install default
```

La primera línea instala el *Python install manager*, el ayudante oficial de python.org. La
segunda trae Python. Si no tienes `winget`, consigue el mismo ayudante en
[python.org](https://www.python.org/downloads/).

## Pruébalo

Abre un terminal nuevo.

```sh
mkdir my-page
cd my-page
echo "Hello, I am running" > index.html
python3 -m http.server 8000 --bind 127.0.0.1
```

En Windows sin WSL, la última línea empieza con `py` en lugar de `python3`.

Abre <http://localhost:8000/>. Ahí está tu página, y el terminal escribe una línea por cada
petición. `--bind 127.0.0.1` significa que solo puede verla tu propio ordenador. Detén el servidor
con Ctrl+C.

**Está hecha cuando** el navegador muestra tus palabras y el terminal muestra
`"GET / HTTP/1.1" 200`.

*Más fácil:* la versión es 3.9 o más.
*Más difícil:* abre una dirección que no existe, como <http://localhost:8000/moon>, y encuentra
el número 404 en el terminal.

## Si algo sale mal

| Ves | Haz esto |
|---|---|
| `Address already in use` | Otro programa ocupa el puerto 8000. Usa 8001 en el comando y en la dirección. |
| No se reconoce `py`, o se abre la Store | Abre en el menú Inicio los *alias de ejecución de aplicaciones* (*Manage app execution aliases*), desactiva las líneas de Python y actívalas otra vez. Abre un terminal nuevo. |
| Una lista de archivos en lugar de tu página | Arrancaste el servidor en otra carpeta. Ctrl+C, `cd my-page`, arranca otra vez. |

**Siguiente:** un servidor hecho para el trabajo de verdad, en la
[primera noche](../first-evening/README.es.md).

*Pasos tomados de: [docs.python.org](https://docs.python.org/3/using/index.html).*
