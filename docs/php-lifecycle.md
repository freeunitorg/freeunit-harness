# PHP lifecycle in an app worker

How your PHP actually runs. References are to `src/nxt_php_sapi.c`.

Unit embeds PHP as a **SAPI**, the same way `php-fpm` or `mod_php` do. It is not
CGI: there is no process fork per request, and the interpreter stays resident.

## Startup, once per application

`nxt_php_setup` (`:420`) runs in the prototype process of the application:

1. **php.ini is located.** `options.file` sets the ini path
   (`nxt_php_set_ini_path`).
2. **The interpreter starts.** `nxt_php_startup` (`:1969`) calls
   `php_module_startup()` — PHP's MINIT phase. Extensions initialize here, once,
   and so does Unit's own extension, `nxt_php_unit_module` (`:270`), which adds
   `fastcgi_finish_request()`.
3. **Options are applied.** `options.admin` and `options.user` are applied as
   `ZEND_INI_SYSTEM` and `ZEND_INI_USER` respectively (`:479`, `:482`). The
   distinction is PHP's: `SYSTEM` entries cannot be overridden at runtime by the
   script, `USER` entries can.

Each worker is a `fork()` of the prototype, and `nxt_php_start` (`:503`) runs in it:
it calls `php_child_init()` on PHP 8.5 and later, and builds the targets. An app can
declare several `targets`; each gets a `root`, `script` and `index`
(`nxt_php_set_target`, `:605`). Without `targets` there is a single implicit target
from the app configuration.

So module startup happens **once per application**, not once per worker or per
request. That includes anything driven by php.ini, `opcache.preload` included. Unit
does not implement preload itself; it applies the ini settings and PHP does the
rest, at module startup.

## Per request

`nxt_php_request_handler` (`:1158`) is invoked by `src/nxt_unit.c` when a
request arrives over the port:

1. The target is selected and the `nxt_unit_request_t` is translated into PHP's
   server context — `$_SERVER`, headers, the request body stream.
2. `php_request_startup()` (`:1807`) — PHP's RINIT. Superglobals are populated,
   per-request extension state initializes, the output buffer opens.
3. The script runs.
4. `php_request_shutdown(NULL)` (`:1926`) — RSHUTDOWN. Output is flushed,
   shutdown functions and destructors run, per-request memory is released.
5. The response goes back to the router over the port.

Shutdown at step 4 is what makes the resident interpreter safe to reuse: PHP's
per-request arena is reset even though the process lives on.

## The async path

`master` has none now. `nxt_php_request_handler_async` and
`nxt_php_request_callback` are no longer in the source (checked at `57bb4c2`), so
the handler above is the one that runs.

## Consequences

**State survives between requests, deliberately.** Statics, singletons, opcache
contents and extension globals persist for the life of the worker. That is where
the performance comes from, and it is also the classic source of
"works on the first request" bugs.

**A worker is spawned on demand.** If an app is configured but idle, the first
request may arrive before a worker exists — the router answers 503 in that
window. Under a slow instrumented build this is wide enough to hit routinely,
and it presents as a spurious failure. Warm the app with requests until you get
a 200 before asserting anything (see `skills/freeunit-debug/SKILL.md`).

**php.ini changes need an application restart, not a config reload of the app's
routes.** They are read at module startup.

**A fatal error takes out the worker, not the server.** Unit restarts it. This
is the process model doing its job, but it means a crash loop looks like
intermittent 5xx rather than a hard down.

**`options.admin` versus `options.user` is a security boundary**, not a
stylistic choice: settings a script must not be able to relax belong in `admin`.
