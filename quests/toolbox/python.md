# Quest: Python

English · [Русский](python.ru.md) · [Español](python.es.md) · [Deutsch](python.de.md) · [Français](python.fr.md) · [Українська](python.uk.md)

[All tools](README.md)

The helper programs of this project are written in Python. In this quest you install it,
and with one command you become a web server yourself.

## Maybe you have it already

Linux, WSL, macOS:

```sh
python3 --version
```

Windows without WSL:

```powershell
py --version
```

You need 3.9 or more. On Windows, a `python` command that only opens the Microsoft Store
is not Python yet.

## Install

**Ubuntu, Debian, WSL**

```sh
sudo apt update
sudo apt install python3
```

**Fedora**

```sh
sudo dnf install python3
```

**macOS.** If you did the [git quest](git.md), you have a Python from Apple, and it is
enough. For a newer one, download the installer from
[python.org](https://www.python.org/downloads/) and keep the suggested answers. Then open the
folder *Python 3.x* in Applications and double-click **Install Certificates.command**:
without it Python cannot download anything.

**Windows without WSL**

```powershell
winget install 9NQ7512CXL7T -e --accept-package-agreements
py install default
```

The first line installs the *Python install manager*, the official helper from python.org.
The second line brings Python itself. Without `winget`, get the same helper from
[python.org](https://www.python.org/downloads/).

## Try it

Open a new terminal.

```sh
mkdir my-page
cd my-page
echo "Hello, I am running" > index.html
python3 -m http.server 8000 --bind 127.0.0.1
```

On Windows without WSL the last line starts with `py` instead of `python3`.

Open <http://localhost:8000/>. Your page is there, and the terminal writes a line for every
request. `--bind 127.0.0.1` means that only your own computer can see it. Stop the server
with Ctrl+C.

**Done when** the browser shows your words and the terminal shows `"GET / HTTP/1.1" 200`.

*Easier:* the version is 3.9 or more.
*Harder:* open an address that does not exist, such as <http://localhost:8000/moon>, and
find the number 404 in the terminal.

## If something goes wrong

| You see | Do this |
|---|---|
| `Address already in use` | Another program has port 8000. Take 8001 in the command and in the address. |
| `py` is not recognized, or the Store opens | Open Start, *Manage app execution aliases*, turn the Python lines off and on. Open a new terminal. |
| A list of files instead of your page | You started the server in another folder. Ctrl+C, `cd my-page`, start again. |

**Next:** a server made for real work, in the [first evening](../first-evening/README.md).

*Steps from: [docs.python.org](https://docs.python.org/3/using/index.html).*
