# Quest: Java

English · [Русский](java.ru.md) · [Español](java.es.md) · [Deutsch](java.de.md) · [Français](java.fr.md) · [Українська](java.uk.md)

[All tools](README.md)

Some of our tools are written in Java. The most interesting one is TLA+: it takes a
small model of the server and tries every order in which things can happen. In this quest
you install Java and run a program of one line.

## Maybe you have it already

```sh
java -version
```

You need a number of 11 or more, for example `openjdk version "21.0.13"`. An old Java
says `1.8`, that is version 8: install a newer one. On a Mac without Java the command exists,
but answers `Unable to locate a Java Runtime`.

## Install

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install default-jdk-headless
```

**Fedora**

```sh
sudo dnf install java-latest-openjdk-devel
```

**macOS and Windows without WSL.** Open
[adoptium.net](https://adoptium.net/temurin/releases) and choose your system, version 25
and *JDK*. For a Mac with an M chip take *aarch64*, for an Intel Mac and most Windows
computers take *x64*. Download the `.pkg` file for macOS or the `.msi` file for Windows, open it and
keep the suggested answers. *Temurin* on that page is the name of this free Java.

## Try it

Open a new terminal. Make a file: type `nano Hello.java`, on Windows without WSL
`notepad Hello.java`. Paste this text and save it. In nano that is Ctrl+O, Enter, Ctrl+X.

```java
class Hello { public static void main(String[] a) { System.out.println("Hello, I am running on Java " + Runtime.version().feature()); } }
```

Run it in the same terminal:

```sh
java Hello.java
```

**Done when** the program answers with its Java version, 11 or more.

*Easier:* `java -version` shows a number of 11 or more.
*Harder:* make the program count from 1 to 10.

## If something goes wrong

| You see | Do this |
|---|---|
| `command not found` or `is not recognized` | Open a new terminal. On Windows run the installer again and check that *Add to PATH* is on. |
| Still the old version | Two Javas live side by side. Ubuntu, Debian: `sudo update-alternatives --config java`. Windows, macOS: remove the old one. |
| `error: file not found: Hello.java` | You are in another folder, or the editor saved `Hello.java.txt`. |

*Steps from: [adoptium.net](https://adoptium.net/installation/). The Linux packages are those
of the distributions.*
