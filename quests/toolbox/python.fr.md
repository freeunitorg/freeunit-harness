# Quête : Python

[English](python.md) · [Русский](python.ru.md) · [Español](python.es.md) · [Deutsch](python.de.md) · Français · [Українська](python.uk.md)

[Tous les outils](README.fr.md)

*Cette traduction a été faite par Claude, et aucune personne de langue maternelle française
ne l'a encore relue. Si vous voyez une erreur, dites-le-nous dans les
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Les petits programmes d'aide de ce projet sont écrits en Python. Dans cette quête, vous l'installez
et, avec une seule commande, vous devenez vous-même un serveur web.

## Vous l'avez peut-être déjà

Linux, WSL, macOS :

```sh
python3 --version
```

Windows sans WSL :

```powershell
py --version
```

Il vous faut la version 3.9 ou plus. Sous Windows, une commande `python` qui ne fait qu'ouvrir le
Microsoft Store n'est pas encore Python.

## Installer

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install python3
```

**Fedora**

```sh
sudo dnf install python3
```

**macOS.** Si vous avez fait la [quête git](git.fr.md), vous avez déjà un Python fourni par Apple, et
il suffit. Pour en avoir un plus récent, téléchargez l'installateur sur
[python.org](https://www.python.org/downloads/) et gardez les réponses proposées. Ouvrez
ensuite le dossier *Python 3.x* dans Applications et double-cliquez sur
**Install Certificates.command** : sans cela, Python ne peut rien télécharger.

**Windows sans WSL**

```powershell
winget install 9NQ7512CXL7T -e --accept-package-agreements
py install default
```

La première ligne installe le *Python install manager*, l'assistant officiel de python.org. La
deuxième apporte Python lui-même. Sans `winget`, prenez le même assistant sur
[python.org](https://www.python.org/downloads/).

## Essayez

Ouvrez un nouveau terminal.

```sh
mkdir my-page
cd my-page
echo "Hello, I am running" > index.html
python3 -m http.server 8000 --bind 127.0.0.1
```

Sous Windows sans WSL, la dernière ligne commence par `py` au lieu de `python3`.

Ouvrez <http://localhost:8000/>. Votre page est là, et le terminal écrit une ligne pour chaque
requête. `--bind 127.0.0.1` veut dire que seul votre propre ordinateur peut la voir. Arrêtez le
serveur avec Ctrl+C.

**C'est fini quand** le navigateur affiche vos mots et le terminal `"GET / HTTP/1.1" 200`.

*Plus facile :* la version est 3.9 ou plus.
*Plus difficile :* ouvrez une adresse qui n'existe pas, comme <http://localhost:8000/moon>, et
trouvez le nombre 404 dans le terminal.

## Si quelque chose ne va pas

| Vous voyez | Faites ceci |
|---|---|
| `Address already in use` | Un autre programme occupe le port 8000. Prenez 8001 dans la commande et dans l'adresse. |
| `py` n'est pas reconnu, ou le Store s'ouvre | Ouvrez dans le menu Démarrer les *alias d'exécution d'application* (*Manage app execution aliases*), désactivez puis réactivez les lignes Python. Ouvrez un nouveau terminal. |
| Une liste de fichiers au lieu de votre page | Vous avez démarré le serveur dans un autre dossier. Ctrl+C, `cd my-page`, redémarrez. |

**Ensuite :** un serveur fait pour le vrai travail, dans la
[première soirée](../first-evening/README.fr.md).

*Étapes tirées de : [docs.python.org](https://docs.python.org/3/using/index.html).*
