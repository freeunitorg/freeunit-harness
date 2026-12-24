# Квест: git

[English](git.md) · Русский · [Español](git.es.md) · [Deutsch](git.de.md) · [Français](git.fr.md) · [Українська](git.uk.md)

[Все инструменты](README.ru.md)

git копирует проект на ваш компьютер и помнит каждое изменение в нём. В этом квесте вы
поставите его и заберёте домой эту самую страницу.

## Может быть, он уже есть

```sh
git --version
```

Строка вроде `git version 2.43.0` значит «да»: переходите к части
[«Попробовать»](#попробовать).

## Поставить

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install git
```

**Fedora**

```sh
sudo dnf install git
```

**macOS.** Откроется окно, нажмите в нём «Установить». Это займёт несколько минут.

```sh
xcode-select --install
```

**Windows без WSL.** Скачайте установщик с
[git-scm.com](https://git-scm.com/install/windows) и соглашайтесь с предложенными
ответами. Или наберите в терминале:

```powershell
winget install --id Git.Git -e --source winget
```

Другие системы: [git-scm.com/install/linux](https://git-scm.com/install/linux).

## Попробовать

Откройте новый терминал.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
git log -3
```

Вы видите три последних изменения проекта: кто их сделал, когда и зачем.

**Готово, когда** `git log -3` показывает три изменения.

*Легче:* `git --version` отвечает числом.
*Сложнее:* измените слово в любом файле и найдите своё изменение командой `git diff`.
Верните файл по имени, например `git restore README.md`.

## Если что-то пошло не так

| Вы видите | Что сделать |
|---|---|
| `command not found` или `is not recognized` | Откройте новый терминал. Если не помогло, поставьте ещё раз. |
| `destination path ... already exists` | Копия уже есть: `cd freeunit-harness`. |
| Список изменений не закрывается | Нажмите `q`. |

**Дальше:** [Docker](docker.ru.md), а потом [«Первый вечер»](../first-evening/README.ru.md). Папка у
вас уже есть, поэтому `git clone` там пропустите.

*Шаги взяты с [git-scm.com](https://git-scm.com/install/).*
