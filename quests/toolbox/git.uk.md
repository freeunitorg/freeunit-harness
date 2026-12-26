# Квест: git

[English](git.md) · [Русский](git.ru.md) · [Español](git.es.md) · [Deutsch](git.de.md) · [Français](git.fr.md) · Українська

[Усі інструменти](README.uk.md)

*Цей переклад зробив Claude, і жоден носій української мови його ще не читав. Якщо бачите
помилку, розкажіть нам в [обговореннях](https://github.com/freeunitorg/freeunit/discussions).*

git копіює проєкт на ваш комп'ютер і пам'ятає кожну зміну в ньому. У цьому квесті ви встановите
його й заберете додому саме цю сторінку.

## Можливо, він у вас уже є

```sh
git --version
```

Рядок на зразок `git version 2.43.0` означає «так»: переходьте до розділу
[«Спробуйте»](#спробуйте).

## Встановлення

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install git
```

**Fedora**

```sh
sudo dnf install git
```

**macOS.** Ця команда відкриє вікно, натисніть у ньому кнопку встановлення. Це триває кілька хвилин.

```sh
xcode-select --install
```

**Windows без WSL.** Завантажте програму встановлення з
[git-scm.com](https://git-scm.com/install/windows) і залишайте запропоновані відповіді. Або наберіть
у терміналі:

```powershell
winget install --id Git.Git -e --source winget
```

Інші системи: [git-scm.com/install/linux](https://git-scm.com/install/linux).

## Спробуйте

Відкрийте новий термінал.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
git log -3
```

Ви побачите три останні зміни цього проєкту: хто їх зробив, коли й навіщо.

**Готово, коли** `git log -3` показує три зміни.

*Легше:* `git --version` відповідає номером.
*Складніше:* змінити слово в будь-якому файлі й знайти свою зміну командою `git diff`. Повернути
файл, як було, можна за його назвою, наприклад `git restore README.md`.

## Якщо щось пішло не так

| Ви бачите | Що зробити |
|---|---|
| `command not found` або `is not recognized` | Відкрийте новий термінал. Якщо не допомогло, встановіть ще раз. |
| `destination path ... already exists` | Копія у вас уже є: `cd freeunit-harness`. |
| Список змін не закривається | Натисніть `q`. |

**Далі:** [Docker](docker.uk.md), а потім [«Перший вечір»](../first-evening/README.uk.md). Тека у
вас уже є, тож `git clone` там пропустіть.

*Кроки взято з: [git-scm.com](https://git-scm.com/install/).*
