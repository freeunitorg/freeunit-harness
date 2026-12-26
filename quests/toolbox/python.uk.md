# Квест: Python

[English](python.md) · [Русский](python.ru.md) · [Español](python.es.md) · [Deutsch](python.de.md) · [Français](python.fr.md) · Українська

[Усі інструменти](README.uk.md)

*Цей переклад зробив Claude, і жоден носій української мови його ще не читав. Якщо бачите
помилку, розкажіть нам в [обговореннях](https://github.com/freeunitorg/freeunit/discussions).*

Допоміжні програми цього проєкту написано мовою Python. У цьому квесті ви встановите його й однією
командою самі станете вебсервером.

## Можливо, він у вас уже є

Linux, WSL, macOS:

```sh
python3 --version
```

Windows без WSL:

```powershell
py --version
```

Потрібна версія 3.9 або новіша. Якщо у Windows команда `python` лише відкриває Microsoft Store, це
ще не Python.

## Встановлення

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install python3
```

**Fedora**

```sh
sudo dnf install python3
```

**macOS.** Якщо ви пройшли [квест про git](git.uk.md), у вас уже є Python від Apple, і його досить.
Щоб мати новіший, завантажте програму встановлення з
[python.org](https://www.python.org/downloads/) і залишайте запропоновані відповіді. Потім
відкрийте в «Програмах» теку *Python 3.x* і двічі клацніть **Install Certificates.command**: без цього
Python не зможе нічого завантажити.

**Windows без WSL**

```powershell
winget install 9NQ7512CXL7T -e --accept-package-agreements
py install default
```

Перший рядок встановлює *Python install manager*, офіційного помічника з python.org. Другий приносить
сам Python. Якщо `winget` немає, візьміть того самого помічника на
[python.org](https://www.python.org/downloads/).

## Спробуйте

Відкрийте новий термінал.

```sh
mkdir my-page
cd my-page
echo "Hello, I am running" > index.html
python3 -m http.server 8000 --bind 127.0.0.1
```

У Windows без WSL останній рядок починається з `py`, а не з `python3`.

Відкрийте <http://localhost:8000/>. Ваша сторінка там, а термінал пише рядок на кожен запит.
`--bind 127.0.0.1` означає, що бачити її може лише ваш комп'ютер. Зупиніть сервер клавішами Ctrl+C.

**Готово, коли** браузер показує ваші слова, а термінал показує `"GET / HTTP/1.1" 200`.

*Легше:* версія 3.9 або новіша.
*Складніше:* відкрити адресу, якої немає, наприклад <http://localhost:8000/moon>, і знайти в
терміналі число 404.

## Якщо щось пішло не так

| Ви бачите | Що зробити |
|---|---|
| `Address already in use` | Порт 8000 зайнятий іншою програмою. Візьміть 8001 у команді й в адресі. |
| Команду `py` не розпізнано, або відкривається Store | Знайдіть у меню «Пуск» псевдоніми виконання застосунків (*Manage app execution aliases*), вимкніть і знову ввімкніть рядки Python. Відкрийте новий термінал. |
| Список файлів замість вашої сторінки | Ви запустили сервер в іншій теці. Ctrl+C, `cd my-page`, запустіть знову. |

**Далі:** сервер для справжньої роботи, у [«Першому вечорі»](../first-evening/README.uk.md).

*Кроки взято з: [docs.python.org](https://docs.python.org/3/using/index.html).*
