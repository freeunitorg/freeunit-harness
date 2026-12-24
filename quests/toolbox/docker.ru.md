# Квест: Docker

[English](docker.md) · Русский · [Español](docker.es.md) · [Deutsch](docker.de.md) · [Français](docker.fr.md) · [Українська](docker.uk.md)

[Все инструменты](README.ru.md)

Docker запускает программу в отдельной коробке, она называется контейнером. Саму программу
вы не ставите, а когда коробку выбросили, от неё ничего не остаётся. В этом квесте вы
запустите свой первый контейнер.

## Может быть, он уже есть

```sh
docker info
```

Длинный список со строкой `Server Version` значит «да»: переходите к части
[«Попробовать»](#попробовать). Ошибка со словом *daemon* значит, что Docker стоит, но спит:
см. [«Docker не отвечает»](#docker-не-отвечает).

## Поставить

**Windows.** Нужно 8 ГБ памяти (RAM). Сначала пройдите [квест про WSL](wsl.ru.md). Если WSL
стоял у вас раньше, наберите в PowerShell `wsl --update`. Потом:

1. Скачайте [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
   и запустите установщик. Оставьте выбранным WSL 2.
2. Запустите Docker Desktop и примите соглашение.
3. Откройте **Settings > Resources > WSL Integration**, проверьте, что Ubuntu включена,
   нажмите **Apply**.
4. В Ubuntu ничего ставить не нужно, Docker Desktop уже всё сделал. Откройте терминал Ubuntu
   и переходите к части [«Попробовать»](#попробовать).

Windows Home запускает только контейнеры Linux. Других нашим квестам и не нужно.

**macOS**

1. Скачайте [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/).
   Для Mac с чипом M выберите *Apple silicon*, для старого — *Intel*. Какой у вас, написано
   в меню Apple, пункт «Об этом Mac».
2. Откройте `Docker.dmg` и перетащите Docker в «Программы».
3. Запустите Docker из «Программ» и примите соглашение.

Docker Desktop работает на трёх последних версиях macOS.

Для вас дома Docker Desktop бесплатный. Государственные организации и компании, где больше
250 сотрудников или больше 10 миллионов долларов в год, должны за него платить.

**Ubuntu** (не в WSL: там за вас всё делает Docker Desktop)

Если вы раньше ставили Docker из пакетов самой Ubuntu (`docker.io`), сначала удалите их, как
написано [на странице Docker](https://docs.docker.com/engine/install/ubuntu/#uninstall-old-versions).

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

Затем разрешите своему пользователю обращаться к Docker, выйдите из системы и войдите снова:

```sh
sudo usermod -aG docker $USER
```

Что вы при этом делаете: у того, кто входит в группу `docker`, на этом компьютере есть
власть администратора. Делайте так на своей машине, а не на общей.

**Debian, Fedora и другие:** идите по странице своей системы в
[документации Docker](https://docs.docker.com/engine/install/), потом добавьте пользователя
в группу, как выше.

## Попробовать

```sh
docker run --rm hello-world
```

Docker скачает крошечную программу, запустит её в коробке, и она напишет
`Hello from Docker!`. Ключ `--rm` значит: после работы выбросить коробку.

**Готово, когда** вы видите `Hello from Docker!`.

*Легче:* `docker info` показывает `Server Version`.
*Сложнее:* `docker run --rm -it ubuntu bash` переносит вас внутрь другого Linux. Осмотритесь
командой `ls /`, выйдите командой `exit`.

## Docker не отвечает

| Вы видите | Что сделать |
|---|---|
| `failed to connect to the docker API` или `Cannot connect to the Docker daemon` | Windows, macOS: запустите Docker Desktop и подождите минуту. Linux: `sudo systemctl start docker`. |
| `permission denied` и `docker.sock` | Выйдите из системы и войдите снова после `usermod`. |
| `command not found` в Ubuntu на Windows | Docker Desktop, **Settings > Resources > WSL Integration**, включите Ubuntu. |
| Docker Desktop пишет, что виртуализация выключена | Включите её в BIOS или UEFI компьютера. Настройка называется по-разному: *VT-x*, *SVM*, *Virtualization*. |

**Дальше:** [«Первый вечер»](../first-evening/README.ru.md). Перейдите в его папку, как сказано в
части [«Где проходить»](../first-evening/README.ru.md#где-проходить), и начните с квеста 2.

*Шаги взяты с [docs.docker.com](https://docs.docker.com/get-started/get-docker/).*
