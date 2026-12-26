# Quête : Java

[English](java.md) · [Русский](java.ru.md) · [Español](java.es.md) · [Deutsch](java.de.md) · Français · [Українська](java.uk.md)

[Tous les outils](README.fr.md)

*Cette traduction a été faite par Claude, et aucune personne de langue maternelle française
ne l'a encore relue. Si vous voyez une erreur, dites-le-nous dans les
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Certains de nos outils sont écrits en Java. Le plus intéressant est TLA+ : il prend un petit
modèle du serveur et essaie tous les ordres dans lesquels les choses peuvent arriver. Dans cette
quête, vous installez Java et vous lancez un programme d'une seule ligne.

## Vous l'avez peut-être déjà

```sh
java -version
```

Il vous faut un numéro à partir de 11, par exemple `openjdk version "21.0.13"`. Un vieux Java dit
`1.8`, c'est la version 8 : installez-en un plus récent. Sur un Mac sans Java, la commande existe,
mais répond `Unable to locate a Java Runtime`.

## Installer

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install default-jdk-headless
```

**Fedora**

```sh
sudo dnf install java-latest-openjdk-devel
```

**macOS et Windows sans WSL.** Ouvrez
[adoptium.net](https://adoptium.net/temurin/releases) et choisissez votre système, la version 25 et
*JDK*. Pour un Mac avec une puce M, prenez *aarch64*, pour un Mac Intel et la plupart des ordinateurs
Windows, prenez *x64*. Téléchargez le fichier `.pkg` pour macOS ou le fichier `.msi` pour Windows, ouvrez-le et
gardez les réponses proposées. Sur cette page, *Temurin* est le nom de ce Java gratuit.

## Essayez

Ouvrez un nouveau terminal. Créez un fichier : tapez `nano Hello.java`, ou sous Windows sans WSL
`notepad Hello.java`. Collez ce texte et enregistrez-le. Dans nano, c'est Ctrl+O, Entrée, Ctrl+X.

```java
class Hello { public static void main(String[] a) { System.out.println("Hello, I am running on Java " + Runtime.version().feature()); } }
```

Lancez-le dans le même terminal :

```sh
java Hello.java
```

**C'est fini quand** le programme répond avec sa version de Java, 11 ou plus.

*Plus facile :* `java -version` affiche un numéro à partir de 11.
*Plus difficile :* faites compter le programme de 1 à 10.

## Si quelque chose ne va pas

| Vous voyez | Faites ceci |
|---|---|
| `command not found` ou `is not recognized` | Ouvrez un nouveau terminal. Sous Windows, relancez l'installateur et vérifiez que *Add to PATH* est activé. |
| Toujours l'ancienne version | Deux Java vivent côte à côte. Ubuntu, Debian : `sudo update-alternatives --config java`. Windows, macOS : supprimez l'ancien. |
| `error: file not found: Hello.java` | Vous êtes dans un autre dossier, ou l'éditeur a enregistré `Hello.java.txt`. |

*Étapes tirées de : [adoptium.net](https://adoptium.net/installation/). Les paquets Linux sont ceux
des distributions.*
