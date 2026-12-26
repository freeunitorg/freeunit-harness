# Quête : Docker

[English](docker.md) · [Русский](docker.ru.md) · [Español](docker.es.md) · [Deutsch](docker.de.md) · Français · [Українська](docker.uk.md)

[Tous les outils](README.fr.md)

*Cette traduction a été faite par Claude, et aucune personne de langue maternelle française
ne l'a encore relue. Si vous voyez une erreur, dites-le-nous dans les
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Docker lance un programme dans sa propre boîte, appelée conteneur. Vous n'installez pas le
programme lui-même, et quand vous jetez la boîte, il n'en reste rien. Dans cette quête, vous
démarrez votre premier conteneur.

## Vous l'avez peut-être déjà

```sh
docker info
```

Une longue liste avec une ligne `Server Version` veut dire oui : passez à
[Essayez](#essayez). Une erreur qui parle du *daemon* veut dire que Docker est installé, mais
endormi : voir [Docker ne répond pas](#docker-ne-répond-pas).

## Installer

**Windows.** Il vous faut 8 Go de mémoire (RAM). Faites d'abord la [quête WSL](wsl.fr.md). Si vous
aviez déjà WSL, tapez `wsl --update` dans PowerShell. Ensuite :

1. Téléchargez [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
   et lancez l'installateur. Laissez WSL 2 sélectionné.
2. Démarrez Docker Desktop et acceptez son contrat.
3. Ouvrez **Settings > Resources > WSL Integration**, vérifiez qu'Ubuntu est activé et choisissez
   **Apply**.
4. N'installez rien dans Ubuntu, Docker Desktop l'a déjà fait. Ouvrez le terminal Ubuntu et passez à
   [Essayez](#essayez).

Windows Home ne lance que des conteneurs Linux. Nos quêtes n'en demandent pas d'autres.

**macOS**

1. Téléchargez [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/).
   Choisissez *Apple silicon* pour un Mac avec une puce M, *Intel* pour un Mac plus ancien. Le menu
   Apple, *À propos de ce Mac*, vous dit lequel vous avez.
2. Ouvrez `Docker.dmg` et faites glisser Docker dans Applications.
3. Démarrez Docker depuis Applications et acceptez son contrat.

Docker Desktop fonctionne sur les trois versions les plus récentes de macOS.

Docker Desktop est gratuit pour vous à la maison. Les organismes publics, et les entreprises de plus
de 250 employés ou de plus de 10 millions de dollars de chiffre d'affaires par an, doivent le payer.

**Ubuntu** (pas dans WSL, où Docker Desktop s'en charge pour vous)

Si vous avez déjà installé Docker à partir des paquets d'Ubuntu (`docker.io`), supprimez-les
d'abord, comme l'explique
[la page de Docker](https://docs.docker.com/engine/install/ubuntu/#uninstall-old-versions).

```sh
sudo apt update
sudo apt install ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${UBUNTU_CODENAME:-$VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt update
sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Permettez ensuite à votre utilisateur de parler à Docker, puis déconnectez-vous et reconnectez-vous :

```sh
sudo usermod -aG docker $USER
```

Sachez ce que vous faites ici : qui est dans le groupe `docker` a les pouvoirs de l'administrateur
sur cet ordinateur. Faites-le sur votre propre machine, pas sur une machine partagée.

**Debian, Fedora et les autres :** suivez la page de votre système dans la
[documentation de Docker](https://docs.docker.com/engine/install/), puis ajoutez votre utilisateur
au groupe comme ci-dessus.

## Essayez

```sh
docker run --rm hello-world
```

Docker télécharge un tout petit programme, le démarre dans une boîte, et celui-ci écrit
`Hello from Docker!`. `--rm` jette la boîte à la fin.

**C'est fini quand** vous voyez `Hello from Docker!`.

*Plus facile :* `docker info` affiche une `Server Version`.
*Plus difficile :* `docker run --rm -it ubuntu bash` vous place dans un autre Linux. Regardez
autour de vous avec `ls /`, sortez avec `exit`.

## Docker ne répond pas

| Vous voyez | Faites ceci |
|---|---|
| `failed to connect to the docker API` ou `Cannot connect to the Docker daemon` | Windows, macOS : démarrez Docker Desktop et attendez une minute. Linux : `sudo systemctl start docker`. |
| `permission denied` avec `docker.sock` | Déconnectez-vous et reconnectez-vous après `usermod`. |
| `command not found` dans Ubuntu sous Windows | Docker Desktop, **Settings > Resources > WSL Integration**, activez Ubuntu. |
| Docker Desktop dit que la virtualisation est désactivée | Activez-la dans le BIOS ou l'UEFI de l'ordinateur. Le nom du réglage varie : *VT-x*, *SVM*, *Virtualization*. |

**Ensuite :** la [première soirée](../first-evening/README.fr.md). Allez dans son dossier comme
l'explique [Où le faire](../first-evening/README.fr.md#où-le-faire), puis commencez à la quête 2.

*Étapes tirées de : [docs.docker.com](https://docs.docker.com/get-started/get-docker/).*
