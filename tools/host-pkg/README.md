# One installer for small programs on a host

`pkg.sh` installs a program that runs by the clock on an Alpine host: a folder of files, a user of its own and one
crontab. Each program needs only a `package.sh`; the commands are the same for all of them.

| Command | What it does |
|---|---|
| `doctor` | says what is missing; changes nothing |
| `install` | files, user, first round, check; the schedule comes last |
| `check` | files unchanged, schedule in place, cron runs, the package's own check |
| `status` | state, since when, schedule, size of the data, the package's own lines |
| `update` | new files, a round, the check; when one fails, the program folder and the schedule come back as they were |
| `remove` | takes the program and the schedule; the data, the settings and the user stay |
| `purge` | shows what would go; `purge --apply` deletes everything, the data too |

```sh
sh pkg.sh -p /path/to/package doctor
sh pkg.sh -p /path/to/package install
```

Exit codes: 0 done or healthy, 1 a problem, 2 wrong usage or a wrong `package.sh`.

## package.sh

It is a shell file that root reads, so install only a package that you have read.

| Name | Meaning |
|---|---|
| `NAME` | also the user, `/usr/local/lib/NAME` and `/var/lib/NAME` |
| `ABOUT` | one line for `status` |
| `FILES`, `SCRIPTS` | plain file names, put with mode 644 and 755 |
| `SETTINGS` | files that the owner edits on the host; an update and `remove` keep them |
| `NEEDS` | commands that must exist |
| `MEMORY_MB` | the least available memory for an install |
| `SCHEDULE`, `ROUND` | five cron fields, and the command of one round; `@LIB@` and `@DIR@` are the two folders |
| `CHECK` | a command that ends with 0 when the program works |
| `FIRST_ROUND` | `no` when the first round cannot work yet, for example without a token |
| `DATA_MODE` | 700 (default), 750 or 755 |
| `pkg_prepare`, `pkg_status` | optional functions: more to prepare as root, more lines for `status`. `set -e` does not work inside `pkg_prepare`, so end each step with `\|\| return 1` |

Example: [tests/host-pkg/demo/package.sh](../tests/host-pkg/demo/package.sh).

## Limits

- An update brings back the program folder and the schedule after a failure, not the data: a program that changes the
  form of its data must be able to read the old form.
- An update that is cut off (a lost connection, Ctrl-C) can leave the program without a schedule and with new,
  unchecked files. Run `update` again.
- Something that is on the host already and was not put there by `pkg.sh` is refused, never taken over. After `remove`
  the name still belongs to the package: if you give it to another program by hand, delete `/var/lib/fu-pkg/NAME` first.
- No OpenRC services, no crontab of root, no routes of FreeUnit, no tokens: do these by hand, as the package says.
- Tested in a container of Alpine only: `tools/tests/host-pkg/run.sh` (needs docker). CI does not run it.
