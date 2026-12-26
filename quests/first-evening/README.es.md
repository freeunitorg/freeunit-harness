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

**En tu ordenador.** Necesitas git y [Docker](https://docs.docker.com/get-started/get-docker/),
en Linux, macOS o WSL en Windows. Si te falta algo, la
[caja de herramientas](../toolbox/README.es.md) tiene una misión corta para cada herramienta.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
```

Después entra en la carpeta de esta noche. Escribe esto en el mismo terminal y pulsa Intro:

```sh
cd quests/first-evening
```

**En un contenedor.** Si solo tienes Docker, en un portátil, en un servidor o en la nube, el
servidor y los archivos de las misiones 2 y 3 caben en una sola imagen. Todavía no está publicada,
así que constrúyela desde esta carpeta:

```sh
docker build -t freeunit-evening .
docker run -d --name evening -p 127.0.0.1:8080:8080 freeunit-evening
```

Abre <http://localhost:8080/>. Después prueba la misión 3 y envía un archivo estropeado:

```sh
docker exec evening ./evening apply configs/broken-1.json
```

FreeUnit lo rechaza y nombra la línea. Así debe ser. Cuando termines, detén el contenedor y
bórralo:

```sh
docker rm -f evening
```

Para editar tu página y la configuración en las misiones 2 y 3, usa `./evening start` como se
explica más abajo: así FreeUnit ve los archivos de esta carpeta.

**¿Solo tienes un navegador?** Haz el calentamiento y la misión 1. Las misiones 2 y 3 arrancan un
servidor de verdad, y este necesita un ordenador con Docker.

## Calentamiento, si te apetece

El [mapa de la ciudad](https://freeunit.andypost.dev/town/) es un paseo
corto por el navegador: las partes de FreeUnit aparecen como lugares y habitantes de una
ciudad. No necesitas nada para él, y puedes saltártelo. El paseo tiene una parada en el
mapa 3D con la misma tarea que la misión 1. Si ya la hiciste allí, empieza aquí por la
[misión 2](#misión-2-arrancar-el-servidor).

## Misión 1. Seguir una petición

Abre el [mapa 3D de FreeUnit](https://freeunit.andypost.dev/town/freeunit-3d/) y mira el
escenario **Petición**. Empieza solo y se repite; el botón **Petición** de abajo lo arranca de
nuevo, y **Pausa** lo detiene. Cada nube es una parte del servidor, y las chispas que van de una a
otra son mensajes. El texto de abajo dice qué ocurre en cada momento.

Fíjate en dos cosas: adónde va la petición cuando tiene que trabajar una aplicación, y
adónde va cuando la respuesta es solo un archivo.

**Está hecha cuando** puedes contar el camino de una petición en tres frases, con tus
propias palabras.

*Más fácil:* señala las nubes en el orden correcto.
*Más difícil:* encuentra el lugar donde una petición espera su turno.

## Misión 2. Arrancar el servidor

```sh
./evening start
```

La primera vez, Docker descarga FreeUnit. Al final verás `FreeUnit is running` y una
dirección. Abre <http://localhost:8080/>.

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
porque el servidor conserva la última configuración buena. Abre
`configs/broken-1.json` en el editor y mira la línea del mensaje y las que tiene encima: el error
suele estar un poco antes. Repáralo, guarda el archivo y ejecuta otra vez el mismo comando, hasta
que la respuesta sea `Reconfiguration done.`

**Segunda.** Haz lo mismo con `configs/broken-2.json`. Ahora el mensaje no nombra una
línea, sino un lugar de la configuración. Busca esa misma palabra en el archivo.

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
| `Docker does not answer` | Arranca Docker y espera un minuto. |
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
