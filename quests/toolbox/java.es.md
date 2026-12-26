# Misión: Java

[English](java.md) · [Русский](java.ru.md) · Español · [Deutsch](java.de.md) · [Français](java.fr.md) · [Українська](java.uk.md)

[Todas las herramientas](README.es.md)

*Esta traducción la ha hecho Claude y todavía no la ha leído ninguna persona que tenga el
español como lengua materna. Si ves un error, cuéntanoslo en
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Algunas de nuestras herramientas están escritas en Java. La más interesante es TLA+: toma un
modelo pequeño del servidor y prueba todos los órdenes en que pueden ocurrir las cosas. En esta
misión instalas Java y ejecutas un programa de una sola línea.

## Quizá ya lo tienes

```sh
java -version
```

Necesitas un número a partir de 11, por ejemplo `openjdk version "21.0.13"`. Un Java antiguo dice
`1.8`, que es la versión 8: instala uno más nuevo. En un Mac sin Java el comando existe, pero
responde `Unable to locate a Java Runtime`.

## Instalar

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install default-jdk-headless
```

**Fedora**

```sh
sudo dnf install java-latest-openjdk-devel
```

**macOS y Windows sin WSL.** Abre
[adoptium.net](https://adoptium.net/temurin/releases) y elige tu sistema, la versión 25 y *JDK*.
Para un Mac con chip M toma *aarch64*, para un Mac con Intel y la mayoría de los ordenadores con
Windows toma *x64*. Descarga el archivo `.pkg` para macOS o el `.msi` para Windows, ábrelo y deja las respuestas
propuestas. *Temurin* es, en esa página, el nombre de este Java gratuito.

## Pruébalo

Abre un terminal nuevo. Crea un archivo: escribe `nano Hello.java`, o en Windows sin WSL
`notepad Hello.java`. Pega este texto y guárdalo. En nano es Ctrl+O, Intro, Ctrl+X.

```java
class Hello { public static void main(String[] a) { System.out.println("Hello, I am running on Java " + Runtime.version().feature()); } }
```

Ejecútalo en el mismo terminal:

```sh
java Hello.java
```

**Está hecha cuando** el programa responde con su versión de Java, 11 o más.

*Más fácil:* `java -version` muestra un número a partir de 11.
*Más difícil:* haz que el programa cuente de 1 a 10.

## Si algo sale mal

| Ves | Haz esto |
|---|---|
| `command not found` o `is not recognized` | Abre un terminal nuevo. En Windows, ejecuta otra vez el instalador y comprueba que *Add to PATH* está activado. |
| Sigue la versión antigua | Hay dos Java conviviendo. Ubuntu, Debian: `sudo update-alternatives --config java`. Windows, macOS: quita el antiguo. |
| `error: file not found: Hello.java` | Estás en otra carpeta, o el editor guardó `Hello.java.txt`. |

*Pasos tomados de: [adoptium.net](https://adoptium.net/installation/). Los paquetes de Linux son
los de las distribuciones.*
