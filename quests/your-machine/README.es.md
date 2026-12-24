# Tu máquina ayuda

[English](README.md) · [Русский](README.ru.md) · Español · [Deutsch](README.de.md) · [Français](README.fr.md) · [Українська](README.uk.md)

*Esta traducción la ha hecho Claude y todavía no la ha leído ninguna persona que tenga el
español como lengua materna. Si ves un error, cuéntanoslo en
[Discussions](https://github.com/freeunitorg/freeunit/discussions).*

Tu ordenador puede comprobar FreeUnit de verdad. Un solo comando mira qué hay instalado y te ofrece
las tareas que encajan. Es una primera prueba con cuatro tareas.

Necesitas git para traer este repositorio, Python 3.9 o más nuevo y una de estas dos cosas: Java 11
o más nuevo, o [Docker](https://docs.docker.com/get-started/get-docker/).

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness/quests/your-machine
./job
```

En Windows escribe `py job` en lugar de `./job`. El comando, por ahora, responde solo en inglés.

## La primera tarea

```sh
./job run request-round-trip
```

FreeUnit pasa una petición a una aplicación y trae la respuesta de vuelta. Lo hacen varios programas
a la vez, y sus pasos pueden mezclarse en miles de órdenes. La tarea los recorre todos en un modelo
pequeño, 115 550 estados, y comprueba que cada petición recibe su respuesta una sola vez. El modelo
está escrito en [TLA+](https://github.com/andypost/freeunit-model/tree/main/formal). Es un modelo
del código, no el código mismo.

Tarda de 10 a 60 segundos. El comando muestra lo que va a hacer y pregunta antes de empezar.

## Tres tareas más

- `./job run old-bug` comprueba el modelo de una versión antigua que tenía un error de verdad. La
  comprobación tiene que encontrarlo. Así ves que puede fallar y que no dice «todo bien» a cualquier
  cosa.
- `./job run three-requests` recorre un millón de estados: tres peticiones, un worker y una señal
  que no debe perderse. Tarda de 1 a 5 minutos.
- `./job run big-one` recorre 19 millones de estados: dos workers, dos peticiones y todos los
  temporizadores. Tarda de 10 a 40 minutos y necesita 1,5 GB de memoria y otro tanto en el disco.
  Nadie más que nosotros la ha ejecutado todavía, así que tu resultado vale algo.

## Compara con alguien

El resultado es un archivo pequeño en `results/`. Lleva un número de control: la misma tarea con el
mismo resultado da el mismo número en cualquier ordenador. Pon dos archivos uno al lado del otro:

```sh
./job compare mine.json yours.json
```

El número muestra que dos resultados son iguales. No demuestra quién hizo el trabajo: cualquiera
puede copiar un archivo. Por eso un resultado solo cuenta cuando otra persona lo repite.

Si el comando dice `This is NOT the result we published` (este no es el resultado que publicamos),
ejecuta la tarea otra vez. Si sigue igual,
[cuéntanoslo](https://github.com/freeunitorg/freeunit-harness/issues) y adjunta el archivo.

## Qué se ejecuta en tu ordenador

- Solo las tareas de [jobs.json](jobs.json). Cada una nombra un commit exacto y las sumas de control
  de sus archivos. Un archivo con otra suma no se usa.
- Con Docker, la tarea no tiene red y solo ve sus propios archivos.
- Con Java es un programa normal con tus permisos, sin contenedor. Si tienes los dos y quieres usar
  Docker, añade `--with docker`.
- Cada tarea tiene un límite de tiempo y de memoria. Normalmente toma la mitad de los hilos del
  procesador; con `--threads 1` toma menos.
- `Ctrl+C` la detiene.
- No se envía nada. El archivo del resultado guarda el sistema, el tipo de procesador y el tiempo,
  y ningún nombre.

Para quitarlo todo, borra las carpetas `cache` y `results`. La imagen de Java se queda en Docker
hasta que la quites con `docker image rm`.
