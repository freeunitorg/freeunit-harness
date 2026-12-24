# Квест: Python

[English](python.md) · Русский · [Español](python.es.md) · [Deutsch](python.de.md) · [Français](python.fr.md) · [Українська](python.uk.md)

[Все инструменты](README.ru.md)

Вспомогательные программы проекта написаны на Python. В этом квесте вы поставите его и
одной командой сами станете веб-сервером.

## Может быть, он уже есть

Linux, WSL, macOS:

```sh
python3 --version
```

Windows без WSL:

```powershell
py --version
```

Нужна версия 3.9 или больше. Если в Windows команда `python` только открывает Microsoft
Store, это ещё не Python.

## Поставить

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install python3
```

**Fedora**

```sh
sudo dnf install python3
```

**macOS.** Если вы прошли [квест про git](git.ru.md), у вас уже есть Python от Apple, и его
хватит. Если нужен новее, скачайте установщик с
[python.org](https://www.python.org/downloads/) и соглашайтесь с предложенными ответами.
Потом откройте в «Программах» папку *Python 3.x* и дважды щёлкните
**Install Certificates.command**: без этого Python ничего не сможет скачать.

**Windows без WSL**

```powershell
winget install 9NQ7512CXL7T -e --accept-package-agreements
py install default
```

Первая строка ставит *Python install manager*, официальный помощник с python.org. Вторая
приносит сам Python. Если `winget` нет, возьмите того же помощника на
[python.org](https://www.python.org/downloads/).

## Попробовать

Откройте новый терминал.

```sh
mkdir my-page
cd my-page
echo "Hello, I am running" > index.html
python3 -m http.server 8000 --bind 127.0.0.1
```

В Windows без WSL последняя строка начинается с `py` вместо `python3`.

Откройте <http://localhost:8000/>. Там ваша страница, а терминал пишет строку на каждый
запрос. `--bind 127.0.0.1` значит, что страницу видит только ваш компьютер. Остановить
сервер: Ctrl+C.

**Готово, когда** браузер показывает ваши слова, а терминал — `"GET / HTTP/1.1" 200`.

*Легче:* версия 3.9 или больше.
*Сложнее:* откройте адрес, которого нет, например <http://localhost:8000/moon>, и найдите
в терминале число 404.

## Если что-то пошло не так

| Вы видите | Что сделать |
|---|---|
| `Address already in use` | Порт 8000 занят другой программой. Возьмите 8001 и в команде, и в адресе. |
| Команда `py` не распознаётся (`is not recognized`), или открывается Store | Откройте «Пуск», найдите *Manage app execution aliases* («Псевдонимы выполнения приложений»), выключите и включите строки Python. Откройте новый терминал. |
| Список файлов вместо вашей страницы | Сервер запущен в другой папке. Ctrl+C, `cd my-page`, запустите снова. |

**Дальше:** сервер для настоящей работы, в [«Первом вечере»](../first-evening/README.ru.md).

*Шаги взяты с [docs.python.org](https://docs.python.org/3/using/index.html).*
