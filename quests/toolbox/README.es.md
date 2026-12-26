# Caja de herramientas: instala lo necesario en tu ordenador

[English](README.md) · [Русский](README.ru.md) · Español · [Deutsch](README.de.md) · [Français](README.fr.md) · [Українська](README.uk.md)

*Esta traducción la ha hecho Claude y todavía no la ha leído ninguna persona que tenga el
español como lengua materna. Si ves un error, cuéntanoslo en
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Misiones cortas, una por herramienta. Cada una instala una herramienta, demuestra que funciona
y te da algo pequeño que hacer con ella. Hazlas en el orden que quieras, y solo cuando otra
misión necesite la herramienta.

| Misión | Qué es | Para qué la necesitas |
|---|---|---|
| [WSL](wsl.es.md) | Un Linux dentro de Windows | Solo en Windows: para la [primera noche](../first-evening/README.es.md) y todo lo que está escrito para un terminal de Linux |
| [git](git.es.md) | Copia un proyecto y recuerda cada cambio | Para traer esta carpeta y enviar tus propios cambios |
| [Docker](docker.es.md) | Ejecuta un programa en su propia caja, sin instalarlo | Para la [primera noche](../first-evening/README.es.md) |
| [Java](java.es.md) | Ejecuta programas escritos en Java | Para comprobar nuestros modelos del servidor con TLA+ |
| [Python](python.es.md) | Ejecuta programas escritos en Python | Para los programas auxiliares de este proyecto |

**En Windows, empieza por [WSL](wsl.es.md).** Después tendrás un terminal de Linux. Para git,
Java y Python sigue la parte de Ubuntu, para Docker la de Windows. git, Java y Python tienen
también una parte para Windows sin WSL.

**¿No puedes instalar nada en tu ordenador?** Date un paseo por el
[mapa de la ciudad](https://freeunit.andypost.dev/town/). Solo necesita un
navegador.

## Palabras

Un **terminal** es una ventana donde se escriben comandos. En Windows se llama *Terminal* o
*PowerShell*, en macOS *Terminal*. Abre uno nuevo después de cada instalación: una ventana vieja
no ve los programas nuevos.

`sudo` al principio de un comando significa «hazlo como administrador». Pide tu contraseña y no
muestra nada mientras escribes. Es normal.

## Qué se ha probado

| Sistema | git | Docker | Java | Python |
|---|---|---|---|---|
| Ubuntu 22.04, 24.04, 26.04 | sí | sí, sin el paso de cerrar la sesión | sí | sí |
| Debian, Fedora | no | no | no | no |
| macOS | no | no | no | no |
| Windows, WSL | no | no | no | no |
| Windows sin WSL | no | – | no | no |

«Sí» significa que la instalación y la tarea principal funcionaron en un contenedor x86-64
limpio. «No» significa que los pasos vienen de la documentación oficial de la herramienta, leída
el 23 de diciembre de 2026, y que aquí nadie los ha recorrido todavía. Si lo haces tú, cuéntanos en
[Discussions](https://github.com/freeunitorg/freeunit/discussions) cómo te ha ido.
