# Misión: Docker

[English](docker.md) · [Русский](docker.ru.md) · Español · [Deutsch](docker.de.md) · [Français](docker.fr.md) · [Українська](docker.uk.md)

[Todas las herramientas](README.es.md)

*Esta traducción la ha hecho Claude y todavía no la ha leído ninguna persona que tenga el
español como lengua materna. Si ves un error, cuéntanoslo en
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Docker ejecuta un programa en su propia caja, que se llama contenedor. El programa en sí no lo
instalas, y cuando tiras la caja no queda nada de él. En esta misión arrancas tu primer
contenedor.

## Quizá ya lo tienes

```sh
docker info
```

Una lista larga con una línea `Server Version` significa que sí: pasa a [Pruébalo](#pruébalo). Un
error que habla del *daemon* significa que Docker está instalado, pero dormido: mira
[Docker no responde](#docker-no-responde).

## Instalar

**Windows.** Necesitas 8 GB de memoria (RAM). Haz primero la [misión de WSL](wsl.es.md). Si ya
tenías WSL de antes, escribe `wsl --update` en PowerShell. Después:

1. Descarga [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
   y ejecuta el instalador. Deja WSL 2 seleccionado.
2. Arranca Docker Desktop y acepta su acuerdo.
3. Abre **Settings > Resources > WSL Integration**, comprueba que Ubuntu está activado y elige
   **Apply**.
4. No instales nada en Ubuntu, Docker Desktop ya lo ha hecho. Abre el terminal de Ubuntu y pasa a
   [Pruébalo](#pruébalo).

Windows Home solo ejecuta contenedores de Linux. Nuestras misiones no necesitan otros.

**macOS**

1. Descarga [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/).
   Elige *Apple silicon* para un Mac con chip M, *Intel* para uno más antiguo. El menú Apple,
   *Acerca de este Mac*, te dice cuál tienes.
2. Abre `Docker.dmg` y arrastra Docker a Aplicaciones.
3. Arranca Docker desde Aplicaciones y acepta su acuerdo.

Docker Desktop funciona en las tres versiones más nuevas de macOS.

Docker Desktop es gratis para ti en casa. Los organismos públicos, y las empresas con más de 250
empleados o con ingresos de más de 10 millones de dólares al año, tienen que pagar por él.

**Ubuntu** (no dentro de WSL, donde Docker Desktop lo hace por ti)

Si antes instalaste Docker desde los paquetes de Ubuntu (`docker.io`), quítalos primero, como
explica [la página de Docker](https://docs.docker.com/engine/install/ubuntu/#uninstall-old-versions).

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

Después permite que tu usuario hable con Docker, cierra la sesión y vuelve a entrar:

```sh
sudo usermod -aG docker $USER
```

Ten claro lo que haces aquí: quien está en el grupo `docker` tiene el poder del administrador en
este ordenador. Hazlo en tu propia máquina, no en una compartida.

**Debian, Fedora y otros:** sigue la página de tu sistema en la
[documentación de Docker](https://docs.docker.com/engine/install/) y después añade tu usuario al
grupo como arriba.

## Pruébalo

```sh
docker run --rm hello-world
```

Docker descarga un programa diminuto, lo arranca en una caja, y el programa escribe
`Hello from Docker!`. `--rm` tira la caja al final.

**Está hecha cuando** ves `Hello from Docker!`.

*Más fácil:* `docker info` muestra una `Server Version`.
*Más difícil:* `docker run --rm -it ubuntu bash` te mete dentro de otro Linux. Mira a tu alrededor
con `ls /` y sal con `exit`.

## Docker no responde

| Ves | Haz esto |
|---|---|
| `failed to connect to the docker API` o `Cannot connect to the Docker daemon` | Windows, macOS: arranca Docker Desktop y espera un minuto. Linux: `sudo systemctl start docker`. |
| `permission denied` con `docker.sock` | Cierra la sesión y vuelve a entrar después de `usermod`. |
| `command not found` en Ubuntu sobre Windows | Docker Desktop, **Settings > Resources > WSL Integration**, activa Ubuntu. |
| Docker Desktop dice que la virtualización está desactivada | Actívala en la BIOS o UEFI del ordenador. El nombre del ajuste varía: *VT-x*, *SVM*, *Virtualization*. |

**Siguiente:** la [primera noche](../first-evening/README.es.md). Entra en su carpeta como dice
[Dónde hacerlo](../first-evening/README.es.md#dónde-hacerlo) y empieza por la misión 2.

*Pasos tomados de: [docs.docker.com](https://docs.docker.com/get-started/get-docker/).*
