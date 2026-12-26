# Quête : WSL, un Linux dans Windows

[English](wsl.md) · [Русский](wsl.ru.md) · [Español](wsl.es.md) · [Deutsch](wsl.de.md) · Français · [Українська](wsl.uk.md)

[Tous les outils](README.fr.md)

*Cette traduction a été faite par Claude, et aucune personne de langue maternelle française
ne l'a encore relue. Si vous voyez une erreur, dites-le-nous dans les
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

La plupart des serveurs du monde tournent sous Linux, et FreeUnit aussi. WSL vous donne un vrai Linux
dans une fenêtre de votre Windows. Votre Windows reste comme il est. Cette quête est réservée à
Windows.

## Vous l'avez peut-être déjà

Dans PowerShell :

```powershell
wsl --list --verbose
```

Une ligne avec `Ubuntu` et un `2` dans la colonne `VERSION` veut dire oui : passez à
[Essayez](#essayez).

## Installer

Il vous faut Windows 11, ou Windows 10 version 2004 ou plus récente. Docker Desktop, si vous le
voulez plus tard, en demande un plus récent : Windows 11 23H2 ou Windows 10 22H2.

1. Ouvrez le menu Démarrer, tapez `PowerShell`, choisissez **Exécuter en tant qu'administrateur**.
2. Tapez :

   ```powershell
   wsl --install
   ```

3. Redémarrez l'ordinateur.
4. Ouvrez **Ubuntu** depuis le menu Démarrer. Il demande un nouveau nom d'utilisateur et un mot de
   passe. Cet utilisateur n'existe que dans Linux, il n'a rien à voir avec votre mot de passe
   Windows. Pendant que vous tapez le mot de passe, vous ne voyez rien. C'est normal. Retenez-le :
   `sudo` vous le demandera.

## Essayez

Dans la fenêtre Ubuntu :

```sh
cat /etc/os-release
cd ~
pwd
```

La première commande dit de quel Linux il s'agit. La dernière affiche votre dossier personnel, par
exemple `/home/anna`. Gardez-y vos projets : dans `/mnt/c`, le disque de Windows, le travail est plus
lent.

**C'est fini quand** `wsl --list --verbose` dans PowerShell affiche Ubuntu avec la version 2, et
qu'Ubuntu vous dit son nom.

*Plus facile :* la fenêtre Ubuntu s'ouvre.
*Plus difficile :* tapez `explorer.exe .` dans Ubuntu et regardez votre dossier Linux dans une
fenêtre Windows.

## Si quelque chose ne va pas

| Vous voyez | Faites ceci |
|---|---|
| L'erreur `0x80370102`, ou un mot sur la virtualisation | Activez la virtualisation dans le BIOS ou l'UEFI de l'ordinateur. Le nom du réglage varie : *VT-x*, *SVM*, *Virtualization*. |
| Le texte d'aide de `wsl` au lieu d'une installation | WSL est là, mais sans Linux : `wsl --install -d Ubuntu`. |
| Version `1` | `wsl --set-version Ubuntu 2` |
| Vous avez oublié le mot de passe Linux | Dans PowerShell : `wsl -u root`, puis `passwd` et votre nom d'utilisateur Linux. |

**Ensuite :** [git](git.fr.md), la partie pour Ubuntu.

*Étapes tirées de : [learn.microsoft.com](https://learn.microsoft.com/en-us/windows/wsl/install).*
