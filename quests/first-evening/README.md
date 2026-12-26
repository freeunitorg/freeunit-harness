# First evening: look inside a server

English · [Русский](README.ru.md) · [Español](README.es.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Українська](README.uk.md)

Three short quests for someone who has never looked inside a server. You will watch
a request travel, start FreeUnit with your own page, then break its settings and
repair them. You need no programming and no AI model.

FreeUnit is a community fork of NGINX Unit. It is a server: a program that waits for
requests and answers them with a page, a file or the result of an application.

This is a new first version. If you get stuck, that is
useful to us: see [Tell us](#tell-us).

## Where to do it

**On your computer.** You need git and [Docker](https://docs.docker.com/get-started/get-docker/),
on Linux, macOS or WSL in Windows. If something is missing, the
[toolbox](../toolbox/README.md) has a short quest for each tool.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
```

Then go to the folder of this evening. Type this in the same terminal and press Enter:

```sh
cd quests/first-evening
```

**In one container.** With only Docker, on a laptop, a server or in a cloud, the server
and the files of quests 2 and 3 fit into one image. It is not published yet, so build it from this folder:

```sh
docker build -t freeunit-evening .
docker run -d --name evening -p 127.0.0.1:8080:8080 freeunit-evening
```

Open <http://localhost:8080/>. Then try quest 3 and send a broken file:

```sh
docker exec evening ./evening apply configs/broken-1.json
```

FreeUnit refuses it and names the line. This is how it should be. When you finish, stop
the container and remove it:

```sh
docker rm -f evening
```

To edit your page and the settings in quests 2 and 3, use `./evening start` as below: it
shows FreeUnit the files of this folder.

**Only a browser?** Do the warm-up and quest 1. Quests 2 and 3 start a real server, and it
needs a computer with Docker.

## Warm-up, if you like

The [city map](https://freeunit.andypost.dev/town/) is a short walk in the browser: the parts of FreeUnit
are places and residents of a city. You need nothing for it, and you can skip it. The
walk stops at the 3D map with the same task as quest 1, so if you did it there, start
here with [quest 2](#quest-2-start-the-server).

## Quest 1. Follow a request

Open the [3D map of FreeUnit](https://freeunit.andypost.dev/town/freeunit-3d/) and
watch the scenario **Request**. It starts by itself and repeats; the button **Request** at the
bottom starts it again, and **Pause** stops it. Each cloud is a part of the server, and the
sparks between them are messages. The text at the bottom says what happens now.

Watch for two things: where the request goes when an application has to work, and
where it goes when the answer is only a file.

**Done when** you can tell the way of a request in three sentences, in your own words.

*Easier:* point at the clouds in the right order.
*Harder:* find the place where a request waits for its turn.

## Quest 2. Start the server

```sh
./evening start
```

The first time, Docker downloads FreeUnit. At the end you see
`FreeUnit is running` and an address. Open <http://localhost:8080/>.

You see "Hello, I am running". Now open `page/index.html` in the editor, change the
words, save, and reload the page.

This is the short way from quest 1: the router takes your file and sends it. No
application works here.

**Done when** the browser shows your own words.

*Easier:* change only the heading.
*Harder:* add a second file, `page/about.html`, and open it in the browser.

## Quest 3. Break it and repair it

FreeUnit takes its settings from a file. Look at `configs/start.json`: `listeners` says
where the server waits, and `routes` says what it does with a request. Three copies of
this file are broken, each in its own way.

**First.**

```sh
./evening apply configs/broken-1.json
```

FreeUnit refuses the file and tells you the line. Reload your page: it still works,
because the server keeps the last good settings. Open `configs/broken-1.json` in the editor
and look at the line from the message and at the lines above it: the mistake is often a little
earlier. Repair it, save the file and run the same command again, until the answer is
`Reconfiguration done.`

**Second.** Do the same with `configs/broken-2.json`. Now the message names a place in
the settings, not a line. Find the same word in the file.

**Third.** Apply `configs/broken-3.json`. FreeUnit accepts it, but the page is gone.
The settings are correct by their form, and still wrong. Compare the file with
`configs/start.json` and find the difference.

**Done when** all three files are repaired and the page is back.

*Stuck for ten minutes?* `./evening apply configs/start.json` brings the page back, and
the [answers](#answers) are below.
*Harder:* break the file in a fourth way, and guess the message before you see it.

When you finish:

```sh
./evening stop
```

## Tell us

Write in [Discussions](https://github.com/freeunitorg/freeunit/discussions) which step
stopped you and what you saw. "I did not understand this word" is a good report.
"It all worked" is useful too.

## If something goes wrong

| You see | Do this |
|---|---|
| `Docker does not answer` | Start Docker and wait a minute. |
| `port is already allocated` or `address already in use` | Another program has port 8080. Use another one: `PORT=8081 ./evening start`, and open that port. |
| `FreeUnit is already running` | `./evening stop`, then start again. |
| The page has not changed | Save the file, then reload. |

## Answers

<details>
<summary>Show the answers to quest 3</summary>

1. `broken-1.json`: a comma is missing after the `}` that closes `listeners`. FreeUnit
   names line 8, where it found the next word. The comma belongs before it, on line 6.
2. `broken-2.json`: `"pass": "roads"` leads nowhere. The section is called `routes`.
3. `broken-3.json`: the folder is `/www/page`, not `/www/pages`. FreeUnit does not check
   that the folder exists, so you learn it only from the 404 page.

</details>
