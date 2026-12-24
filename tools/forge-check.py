#!/usr/bin/env python3
"""Check the results that players send, and count who confirmed what.

Usage:
  tools/forge-check.py pull FORGE --base COMMIT --head COMMIT --author LOGIN
        check a pull request in the git repository FORGE: it adds results of
        its author and changes nothing else. It reads the files out of git and
        needs no checkout of them. COMMIT may be a branch
  tools/forge-check.py table FORGE
        print the results as a Markdown table

A result is results/<job>/<login>.json, made by quests/your-machine/job. Each
value in it is checked against a fixed form, so no text of a stranger gets in.
The check number proves only that the results are equal: a file can be copied.
So a result is "confirmed" when two people sent the same one, and never by a
single person.

Exit: 0 fine, 1 a fault, with one line for each.
"""
import argparse
import importlib.machinery
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
QUEST = ROOT / 'quests/your-machine'
loader = importlib.machinery.SourceFileLoader('quest_job', str(QUEST / 'job'))
job = importlib.util.module_from_spec(importlib.util.spec_from_loader('quest_job', loader))
sys.dont_write_bytecode = True
loader.exec_module(job)

PATH = re.compile(r'results/([a-z0-9-]{1,60})/([a-z0-9-]{1,39})\.json')
SYSTEMS = ('Linux', 'Darwin', 'Windows')
ARCHS = ('x86_64', 'AMD64', 'aarch64', 'arm64', 'ARM64', 'i686', 'x86', 'armv7l', 'riscv64',
         'ppc64le', 's390x', 'loongarch64')
MAX_BYTES = 4000


def once(pairs):
    """A JSON object with a key twice hides the first value from every check."""
    if len(dict(pairs)) != len(pairs):
        raise ValueError('a key is there twice')
    return dict(pairs)


def whole(value, low, high):
    return type(value) is int and low <= value <= high


def faults(text, name, jobs, tools):
    """What is wrong with the text of a result for the job called name."""
    try:
        record = json.loads(text, object_pairs_hook=once)
    except (ValueError, RecursionError):
        return ['not correct JSON']
    if not isinstance(record, dict) or set(record) != job.KEYS:
        return [f'the keys must be {", ".join(sorted(job.KEYS))}']
    known = jobs.get(name)
    if known is None:
        return [f'there is no job "{name}"']
    found = []
    source = known['source']
    for key, right in (('format', 'fu-result/1'), ('job', name), ('commit', source['commit']),
                       ('files', source['files']), ('tool', tools[known['runner']]['sha256'])):
        if record[key] != right:
            found.append(f'"{key}" is not the one of this job; run the newest version of the job')
    result, machine = record['result'], record['machine']
    if not (isinstance(result, dict) and set(result) == {'verdict', 'states'}
            and ((result['verdict'] == 'holds' and whole(result['states'], 1, 10**12))
                 or (result['verdict'] == 'broken' and result['states'] is None))):
        found.append('"result" has a wrong form')
    if not (isinstance(machine, dict)
            and set(machine) == {'system', 'arch', 'with', 'threads', 'seconds'}
            and machine['system'] in SYSTEMS and machine['with'] in ('java', 'docker')
            and machine['arch'] in ARCHS
            and whole(machine['threads'], 1, 4096)
            and type(machine['seconds']) in (int, float) and 0 <= machine['seconds'] < 10**6):
        found.append('"machine" has a wrong form')
    # One spelling only: spaces and endless digits could carry a text.
    if not found and text.replace('\r\n', '\n').rstrip('\n') != job.as_text(record).rstrip('\n'):
        found.append('send the file as it is, without changes')
    if not found and record['number'] != job.number(record):
        found.append('the check number does not fit the content')
    return found


def pull(forge, base, head, author, listing):
    """The faults of a pull request, one line for each.

    It looks at what the merge would change in base. A comparison with the
    common ancestor, as "git diff base...head" makes it, can be fooled: with two
    of them a merge can delete the file of another person, and nothing shows it.
    """
    def git(*command):
        return subprocess.run(['git', '-C', str(forge), *command], check=True,
                              stdout=subprocess.PIPE).stdout.decode('utf-8', 'replace')
    jobs = {one['id']: one for one in listing['jobs']}
    found, seen = [], 0
    try:
        merged = git('merge-tree', '--write-tree', base, head).split()[0]
    except subprocess.CalledProcessError:
        return ['the pull request does not merge; start again from the newest version of the '
                'branch']
    lines = git('diff', '--raw', '--no-renames', '-z', base, merged).split('\0')
    for change, name in zip(lines[::2], lines[1::2]):
        _, mode, _, blob, _ = change.split()
        seen += 1
        place = PATH.fullmatch(name)
        if not place or mode != '100644':
            found.append(f'{ascii(name)}: only files results/<job>/<your GitHub name>.json may '
                         'be added')
            continue
        if place.group(2) != author.lower():
            found.append(f'{name}: the file must have the name of the person who sends it')
        if int(git('cat-file', '-s', blob)) > MAX_BYTES:
            found.append(f'{name}: too long')
            continue
        found += [f'{name}: {one}'
                  for one in faults(git('cat-file', 'blob', blob), place.group(1), jobs,
                                    listing['tools'])]
    return found if seen else ['the pull request changes nothing']


def table(forge, listing):
    """The accepted results as Markdown. A result of an older version of a job is left out."""
    jobs = {one['id']: one for one in listing['jobs']}
    lines = ['| Job | Result | Check number | People | State |', '|---|---|---|---|---|']
    for name, one in jobs.items():
        numbers = {}
        for path in sorted((forge / 'results' / name).glob('*.json')):
            text = path.read_text(encoding='utf-8')
            if PATH.fullmatch(f'results/{name}/{path.name}') \
                    and not faults(text, name, jobs, listing['tools']):
                record = json.loads(text)
                numbers.setdefault(record['number'], (record['result'], []))[1].append(path.stem)
        if not numbers:
            lines.append(f"| {name} | | | | nobody has sent a result yet |")
        for number, (result, people) in numbers.items():
            states = f", {result['states']:,} states" if result['states'] else ''
            state = 'confirmed' if len(people) > 1 else 'waits for a second person'
            if result != one['published'] or len(numbers) > 1:
                state = f'**differs, look at it**, {state}'
            lines.append(f"| {name} | {result['verdict']}{states} | `{number}` | "
                         f"{', '.join(people)} | {state} |")
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    one = commands.add_parser('pull')
    one.add_argument('forge', type=pathlib.Path)
    one.add_argument('--base', required=True)
    one.add_argument('--head', default='HEAD')
    one.add_argument('--author', required=True)
    commands.add_parser('table').add_argument('forge', type=pathlib.Path)
    args = parser.parse_args(argv)
    listing = json.loads((QUEST / 'jobs.json').read_text(encoding='utf-8'))
    if args.command == 'table':
        print(table(args.forge, listing))
        return 0
    found = pull(args.forge, args.base, args.head, args.author, listing)
    print('\n'.join(found) or 'The result is fine. It is confirmed when another person sends '
          'the same one.')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
