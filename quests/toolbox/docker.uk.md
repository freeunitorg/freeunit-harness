# Квест: Docker

[English](docker.md) · [Русский](docker.ru.md) · [Español](docker.es.md) · [Deutsch](docker.de.md) · [Français](docker.fr.md) · Українська

[Усі інструменти](README.uk.md)

*Цей переклад зробив Claude, і жоден носій української мови його ще не читав. Якщо бачите
помилку, розкажіть нам в [обговореннях](https://github.com/freeunitorg/freeunit/discussions).*

Docker запускає програму в окремій коробці, яка називається контейнером. Саму програму ви не
встановлюєте, і коли викидаєте коробку, від неї нічого не лишається. У цьому квесті ви запустите
свій перший контейнер.

## Можливо, він у вас уже є

```sh
docker info
```

Довгий список із рядком `Server Version` означає «так»: переходьте до розділу
[«Спробуйте»](#спробуйте). Помилка зі словом *daemon* означає, що Docker встановлено, але він
спить: дивіться [«Docker не відповідає»](#docker-не-відповідає).

## Встановлення

**Windows.** Потрібно 8 ГБ пам'яті (RAM). Спершу пройдіть [квест про WSL](wsl.uk.md). Якщо WSL був у
вас і раніше, наберіть у PowerShell `wsl --update`. Потім:

1. Завантажте [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
   і запустіть програму встановлення. Залиште вибраним WSL 2.
2. Запустіть Docker Desktop і прийміть його угоду.
3. Відкрийте **Settings > Resources > WSL Integration**, перевірте, що Ubuntu ввімкнено, і
   виберіть **Apply**.
4. В Ubuntu нічого не встановлюйте, Docker Desktop уже все зробив. Відкрийте термінал Ubuntu й
   переходьте до розділу [«Спробуйте»](#спробуйте).

Windows Home запускає лише контейнери Linux. Інші для наших квестів не потрібні.

**macOS**

1. Завантажте [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/).
   Виберіть *Apple silicon* для Mac із чипом M, *Intel* для старішого. Який саме у вас, підкаже
   меню Apple, пункт *Про цей Mac*.
2. Відкрийте `Docker.dmg` і перетягніть Docker до теки «Програми».
3. Запустіть Docker із теки «Програми» і прийміть його угоду.

Docker Desktop працює на трьох найновіших версіях macOS.

Удома Docker Desktop для вас безкоштовний. Державні установи, а також компанії, де понад 250
працівників або понад 10 мільйонів доларів доходу на рік, мають за нього платити.

**Ubuntu** (не у WSL, там це робить за вас Docker Desktop)

Якщо ви раніше встановили Docker із пакетів Ubuntu (`docker.io`), спершу видаліть їх, як описано на
[сторінці Docker](https://docs.docker.com/engine/install/ubuntu/#uninstall-old-versions).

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

Потім дозвольте своєму користувачеві говорити з Docker, вийдіть із системи й увійдіть знову:

```sh
sudo usermod -aG docker $USER
```

Знайте, що саме ви тут робите: хто належить до групи `docker`, той має на цьому комп'ютері владу
адміністратора. Робіть це на власній машині, а не на спільній.

**Debian, Fedora та інші:** ідіть за сторінкою для своєї системи в
[документації Docker](https://docs.docker.com/engine/install/), а потім додайте свого користувача до
групи, як показано вище.

## Спробуйте

```sh
docker run --rm hello-world
```

Docker завантажить крихітну програму, запустить її в коробці, і вона напише
`Hello from Docker!`. Наприкінці `--rm` викине коробку.

**Готово, коли** ви бачите `Hello from Docker!`.

*Легше:* `docker info` показує `Server Version`.
*Складніше:* `docker run --rm -it ubuntu bash` переносить вас усередину іншого Linux. Роздивіться
довкола командою `ls /`, а вийдіть командою `exit`.

## Docker не відповідає

| Ви бачите | Що зробити |
|---|---|
| `failed to connect to the docker API` або `Cannot connect to the Docker daemon` | Windows, macOS: запустіть Docker Desktop і зачекайте хвилину. Linux: `sudo systemctl start docker`. |
| `permission denied` разом із `docker.sock` | Після `usermod` вийдіть із системи й увійдіть знову. |
| `command not found` в Ubuntu у Windows | Docker Desktop, **Settings > Resources > WSL Integration**, увімкніть Ubuntu. |
| Docker Desktop каже, що віртуалізацію вимкнено | Увімкніть її в BIOS або UEFI комп'ютера. Назва налаштування буває різна: *VT-x*, *SVM*, *Virtualization*. |

**Далі:** [«Перший вечір»](../first-evening/README.uk.md). Перейдіть до його теки, як описано в розділі
[«Де проходити»](../first-evening/README.uk.md#де-проходити), і починайте з квесту 2.

*Кроки взято з: [docs.docker.com](https://docs.docker.com/get-started/get-docker/).*
