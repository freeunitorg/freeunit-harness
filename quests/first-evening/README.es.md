# Primera noche: mirar dentro de un servidor

[English](README.md) · [Русский](README.ru.md) · Español · [Deutsch](README.de.md) · [Français](README.fr.md) · [Українська](README.uk.md)

*Esta traducción la ha hecho Claude y todavía no la ha leído ninguna persona que tenga el
español como lengua materna. Si ves un error, [cuéntanoslo](#cuéntanos).*

Tres misiones cortas para quien nunca ha mirado dentro de un servidor. Vas a seguir el
viaje de una petición, a arrancar FreeUnit con tu propia página y luego a estropear su
configuración y repararla. No hace falta saber programar ni tener un modelo de IA.

FreeUnit es un fork de NGINX Unit que mantiene la comunidad. Es un servidor: un programa
que espera peticiones y las responde con una página, un archivo o el resultado de una
aplicación.

Esta es una primera versión, recién hecha. Si te atascas, nos sirve saberlo: mira
[Cuéntanos](#cuéntanos).

## Dónde hacerlo

**En el navegador.** Necesitas una cuenta de GitHub.

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/freeunitorg/freeunit-harness?quickstart=1)

GitHub abre un editor con un terminal, una ventana donde se escriben comandos. El primer
arranque tarda unos minutos. Codespaces tiene una
[cuota mensual gratuita](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces).
Al terminar, detén o borra el codespace para que no la gaste.

**En tu ordenador.** Necesitas git y [Docker](https://docs.docker.com/get-started/get-docker/),
en Linux, macOS o WSL en Windows.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
```

En los dos casos, entra en la carpeta de esta noche:

```sh
cd quests/first-evening
```

## Calentamiento, si te apetece

El [mapa de la ciudad](https://claude.ai/artifact/SsctSW2zTyuQwVaiyrH7az) es un paseo
corto por el navegador: las partes de FreeUnit aparecen como lugares y habitantes de una
ciudad. No necesitas nada para él, y puedes saltártelo. El paseo tiene una parada en el
mapa 3D con la misma tarea que la misión 1. Si ya la hiciste allí, empieza aquí por la
[misión 2](#misión-2-arrancar-el-servidor).

## Misión 1. Seguir una petición

Abre el [mapa 3D de FreeUnit](https://claude.ai/artifact/6439ppbEhypfMdUKHPXBbW) y pon en
marcha el escenario **Petición**. Cada nube es una parte del servidor, y las chispas
que van de una a otra son mensajes.

Fíjate en dos cosas: adónde va la petición cuando tiene que trabajar una aplicación, y
adónde va cuando la respuesta es solo un archivo.

**Está hecha cuando** puedes contar el camino de una petición en tres frases, sin mirar.

*Más fácil:* señala las nubes en el orden correcto.
*Más difícil:* encuentra el lugar donde una petición espera su turno.

## Misión 2. Arrancar el servidor

```sh
./evening start
```

La primera vez, Docker descarga FreeUnit. Al final verás `FreeUnit is running` y una
dirección. Abre <http://localhost:8080/>. En Codespaces, abre la pestaña **Ports** y elige
la dirección del puerto 8080.

Verás «Hello, I am running». Ahora abre `page/index.html` en el editor, cambia las
palabras, guarda el archivo y recarga la página.

Este es el camino corto de la misión 1: el router toma tu archivo y lo envía. Aquí no
trabaja ninguna aplicación.

**Está hecha cuando** el navegador muestra tus propias palabras.

*Más fácil:* cambia solo el título.
*Más difícil:* añade un segundo archivo, `page/about.html`, y ábrelo en el navegador.

## Misión 3. Estropear y reparar

FreeUnit toma su configuración de un archivo. Mira `configs/start.json`: `listeners` dice
dónde espera el servidor, y `routes` dice qué hace con una petición. Hay tres copias de
este archivo estropeadas, cada una a su manera.

**Primera.**

```sh
./evening apply configs/broken-1.json
```

FreeUnit rechaza el archivo y te dice la línea. Recarga tu página: sigue funcionando,
porque el servidor conserva la última configuración buena. Repara el archivo y aplícalo
otra vez, hasta que la respuesta sea `Reconfiguration done.`

**Segunda.** Haz lo mismo con `configs/broken-2.json`. Ahora el mensaje no nombra una
línea, sino un lugar de la configuración.

**Tercera.** Aplica `configs/broken-3.json`. FreeUnit lo acepta, pero la página ha
desaparecido. La configuración es correcta en su forma y aun así está mal. Compara el
archivo con `configs/start.json` y encuentra la diferencia.

**Está hecha cuando** los tres archivos están reparados y la página ha vuelto.

*¿Diez minutos sin avanzar?* `./evening apply configs/start.json` devuelve la página, y
las [respuestas](#respuestas) están más abajo.
*Más difícil:* estropea el archivo de una cuarta manera y adivina el mensaje antes de verlo.

Cuando termines:

```sh
./evening stop
```

## Cuéntanos

Escribe en [Discussions](https://github.com/freeunitorg/freeunit/discussions) en qué paso
te detuviste y qué viste. «No entendí esta palabra» es un buen informe. «Todo ha
funcionado» también sirve.

## Si algo sale mal

| Ves | Haz esto |
|---|---|
| `Docker does not answer` | Arranca Docker y espera un minuto. En un codespace nuevo, espera a que termine la instalación. |
| `port is already allocated` o `address already in use` | Otro programa ocupa el puerto 8080. Usa otro: `PORT=8081 ./evening start`, y abre ese puerto. |
| `FreeUnit is already running` | `./evening stop`, y arranca otra vez. |
| La página no ha cambiado | Guarda el archivo y recarga la página. |

## Respuestas

<details>
<summary>Mostrar las respuestas de la misión 3</summary>

1. `broken-1.json`: falta una coma después de la `}` que cierra `listeners`. FreeUnit
   nombra la línea 8, donde encontró la palabra siguiente. La coma va antes, en la línea 6.
2. `broken-2.json`: `"pass": "roads"` no lleva a ninguna parte. La sección se llama `routes`.
3. `broken-3.json`: la carpeta es `/www/page`, no `/www/pages`. FreeUnit no comprueba que la
   carpeta exista, así que solo te enteras por la página 404.

</details>
