# Quest: Docker

English · [Русский](docker.ru.md) · [Español](docker.es.md) · [Deutsch](docker.de.md) · [Français](docker.fr.md) · [Українська](docker.uk.md)

[All tools](README.md)

Docker runs a program in its own box, called a container. You do not install the program
itself, and when you throw the box away, nothing is left of it. In this quest you
start your first container.

## Maybe you have it already

```sh
docker info
```

A long list with a `Server Version` line means yes: go to [Try it](#try-it). An error about
the *daemon* means that Docker is installed but asleep: see
[Docker does not answer](#docker-does-not-answer).

## Install

**Windows.** You need 8 GB of memory (RAM). Do the [WSL quest](wsl.md) first. If you had WSL
before, type `wsl --update` in PowerShell. Then:

1. Download [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
   and run the installer. Keep WSL 2 selected.
2. Start Docker Desktop and accept its agreement.
3. Open **Settings > Resources > WSL Integration**, check that Ubuntu is on, select
   **Apply**.
4. Do not install anything in Ubuntu, Docker Desktop has done it. Open the Ubuntu terminal
   and go to [Try it](#try-it).

Windows Home runs only Linux containers. Our quests need no others.

**macOS**

1. Download [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/).
   Choose *Apple silicon* for a Mac with an M chip, *Intel* for an older one. The Apple menu,
   *About This Mac*, tells you which one you have.
2. Open `Docker.dmg` and drag Docker into Applications.
3. Start Docker from Applications and accept its agreement.

Docker Desktop works on the three newest versions of macOS.

Docker Desktop is free for you at home. Government organizations, and companies with more
than 250 employees or more than $10 million a year, must pay for it.

**Ubuntu** (not in WSL, where Docker Desktop does this for you)

If you installed Docker before from the packages of Ubuntu (`docker.io`), remove them first,
as [the Docker page](https://docs.docker.com/engine/install/ubuntu/#uninstall-old-versions)
says.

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

Then let your user talk to Docker, and log out and in again:

```sh
sudo usermod -aG docker $USER
```

Know what you do here: whoever is in the group `docker` has the power of the administrator
on this computer. Do it on your own machine, not on a shared one.

**Debian, Fedora and others:** follow the page for your system in the
[Docker documentation](https://docs.docker.com/engine/install/), then add your user to the
group as above.

## Try it

```sh
docker run --rm hello-world
```

Docker downloads a tiny program, starts it in a box, and it writes
`Hello from Docker!`. `--rm` throws the box away at the end.

**Done when** you see `Hello from Docker!`.

*Easier:* `docker info` shows a `Server Version`.
*Harder:* `docker run --rm -it ubuntu bash` puts you inside another Linux. Look around with
`ls /`, leave with `exit`.

## Docker does not answer

| You see | Do this |
|---|---|
| `failed to connect to the docker API` or `Cannot connect to the Docker daemon` | Windows, macOS: start Docker Desktop and wait a minute. Linux: `sudo systemctl start docker`. |
| `permission denied` with `docker.sock` | Log out and in again after `usermod`. |
| `command not found` in Ubuntu on Windows | Docker Desktop, **Settings > Resources > WSL Integration**, turn Ubuntu on. |
| Docker Desktop says that virtualization is off | Turn it on in the BIOS or UEFI of the computer. The name of the setting differs: *VT-x*, *SVM*, *Virtualization*. |

**Next:** the [first evening](../first-evening/README.md). Go to its folder as
[Where to do it](../first-evening/README.md#where-to-do-it) says, then start from quest 2.

*Steps from: [docs.docker.com](https://docs.docker.com/get-started/get-docker/).*
