# Misión: WSL, un Linux dentro de Windows

[English](wsl.md) · [Русский](wsl.ru.md) · Español · [Deutsch](wsl.de.md) · [Français](wsl.fr.md) · [Українська](wsl.uk.md)

[Todas las herramientas](README.es.md)

*Esta traducción la ha hecho Claude y todavía no la ha leído ninguna persona que tenga el
español como lengua materna. Si ves un error, cuéntanoslo en
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

La mayoría de los servidores del mundo funcionan con Linux, y FreeUnit también. WSL te da un Linux
de verdad en una ventana de tu Windows. Tu Windows se queda como está. Esta misión es solo para
Windows.

## Quizá ya lo tienes

En PowerShell:

```powershell
wsl --list --verbose
```

Una línea con `Ubuntu` y un `2` en la columna `VERSION` significa que sí: pasa a
[Pruébalo](#pruébalo).

## Instalar

Necesitas Windows 11, o Windows 10 versión 2004 o posterior. Docker Desktop, si lo quieres más
tarde, pide uno más nuevo: Windows 11 23H2 o Windows 10 22H2.

1. Abre el menú Inicio, escribe `PowerShell` y elige **Ejecutar como administrador**.
2. Escribe:

   ```powershell
   wsl --install
   ```

3. Reinicia el ordenador.
4. Abre **Ubuntu** desde el menú Inicio. Te pide un nombre de usuario nuevo y una contraseña. Este
   usuario es solo de Linux, no tiene nada que ver con tu contraseña de Windows. Mientras escribes
   la contraseña no ves nada. Es normal. Recuérdala: `sudo` te la pedirá.

## Pruébalo

En la ventana de Ubuntu:

```sh
cat /etc/os-release
cd ~
pwd
```

El primer comando dice qué Linux es este. El último muestra tu carpeta personal, por ejemplo
`/home/anna`. Guarda allí tus proyectos: en `/mnt/c`, el disco de Windows, se trabaja más
despacio.

**Está hecha cuando** `wsl --list --verbose` en PowerShell muestra Ubuntu con la versión 2, y
Ubuntu te dice su nombre.

*Más fácil:* la ventana de Ubuntu se abre.
*Más difícil:* escribe `explorer.exe .` en Ubuntu y mira tu carpeta de Linux en una ventana de
Windows.

## Si algo sale mal

| Ves | Haz esto |
|---|---|
| El error `0x80370102`, o algo sobre la virtualización | Activa la virtualización en la BIOS o UEFI del ordenador. El nombre del ajuste varía: *VT-x*, *SVM*, *Virtualization*. |
| El texto de ayuda de `wsl` en lugar de una instalación | WSL está, pero no hay ningún Linux: `wsl --install -d Ubuntu`. |
| Versión `1` | `wsl --set-version Ubuntu 2` |
| Olvidaste la contraseña de Linux | En PowerShell: `wsl -u root`, después `passwd` y tu nombre de usuario de Linux. |

**Siguiente:** [git](git.es.md), la parte de Ubuntu.

*Pasos tomados de: [learn.microsoft.com](https://learn.microsoft.com/en-us/windows/wsl/install).*
