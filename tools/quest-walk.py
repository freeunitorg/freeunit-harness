#!/usr/bin/env python3
"""Walk through quests 2 and 3 of the first evening, as its reader does.

Usage: tools/quest-walk.py [--image IMAGE] [--port N]

Starts a real FreeUnit in Docker, changes the page, breaks the settings in the
three ways of the quest and repairs them. Then the same in the one container of
quests/first-evening/Dockerfile. It checks what the pages promise: the page
stays while a broken file is refused, the message names line 8, and so on.
Run it with a new image before that image reaches the readers:

  tools/quest-walk.py --image ghcr.io/freeunitorg/freeunit:1.37.4-minimal

It works in a copy of the quest. A container named freeunit-first-evening must
not run. Exit: 0 all is as written, 1 a step went another way.
"""
import argparse
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

QUEST = pathlib.Path(__file__).resolve().parent.parent / 'quests/first-evening'
IMAGE = 'ghcr.io/freeunitorg/freeunit:latest-minimal'
NAME = 'fu-quest-walk'


def page(port, path='/'):
    """Status and text of a page."""
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}{path}', timeout=10) as answer:
            return answer.status, answer.read().decode()
    except urllib.error.HTTPError as error:
        with error:
            return error.code, ''


class Walk:
    def __init__(self, port):
        self.port, self.wrong = port, 0

    def step(self, what, fine, seen=''):
        print(f"{'ok   ' if fine else 'WRONG'} {what}")
        if not fine:
            self.wrong += 1
            print(f'      {seen}')

    def call(self, what, command, code, *words, **more):
        """Run a command; it must end with this code and say these words."""
        done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              check=False, timeout=300, **more)
        text = done.stdout.decode('utf-8', 'replace')
        self.step(what, done.returncode == code and all(w in text for w in words),
                  f'exit code {done.returncode}, expected {code} and {words}: {text}')

    def shows(self, what, status, words=''):
        seen = page(self.port)
        self.step(what, seen[0] == status and words in seen[1], seen)

    def breaks(self, evening, words, **more):
        """Quest 3. evening is the command, words is a part of the page."""
        self.call('broken-1 is refused at line 8', [*evening, 'apply', 'configs/broken-1.json'],
                  1, 'error', '"line": 8', **more)
        self.shows('the page is still there', 200, words)
        self.call('broken-2 is refused, the message names a place',
                  [*evening, 'apply', 'configs/broken-2.json'], 1, 'error', 'roads', **more)
        self.shows('the page is still there', 200, words)
        self.call('broken-3 is taken', [*evening, 'apply', 'configs/broken-3.json'],
                  0, 'Reconfiguration done.', **more)
        self.shows('the page is gone', 404)
        self.call('start.json repairs it', [*evening, 'apply', 'configs/start.json'],
                  0, 'Reconfiguration done.', **more)
        self.shows('the page is back', 200, words)
        self.call('show prints the settings', [*evening, 'show'], 0, '/www/page$uri', **more)


def on_the_computer(walk, folder, image):
    env = dict(os.environ, PORT=str(walk.port), IMAGE=image)
    more = {'cwd': folder, 'env': env}
    evening = ['./evening']
    try:
        walk.call('start', [*evening, 'start'], 0, 'FreeUnit is running', **more)
        walk.shows('the first page', 200, 'Hello, I am running')
        mine = folder / 'page/index.html'
        mine.write_text(mine.read_text().replace('Hello, I am running', 'My own words'))
        walk.shows('the changed page', 200, 'My own words')
        (folder / 'page/about.html').write_text('second page')
        seen = page(walk.port, '/about.html')
        walk.step('a second page', seen == (200, 'second page'), seen)
        walk.call('a second start is refused', [*evening, 'start'], 1, 'already running', **more)
        walk.breaks(evening, 'My own words', **more)
    finally:
        walk.call('stop', [*evening, 'stop'], 0, 'FreeUnit is stopped.', **more)


def in_one_container(walk, folder, image):
    recipe = folder / 'Dockerfile'
    recipe.write_text(recipe.read_text().replace(f'FROM {IMAGE}', f'FROM {image}'))
    walk.call('build', ['docker', 'build', '--no-cache', '-q', '-t', NAME, str(folder)], 0)
    try:
        walk.call('run', ['docker', 'run', '-d', '--name', NAME, '-p',
                          f'127.0.0.1:{walk.port}:8080', NAME], 0)
        # At once, as a reader does who pastes all lines together.
        walk.breaks(['docker', 'exec', NAME, './evening'], 'Hello, I am running')
        walk.call('stop is left to docker', ['docker', 'exec', NAME, './evening', 'stop'],
                  1, 'docker')
    finally:
        for command in (['rm', '-f', NAME], ['rmi', '-f', NAME]):
            subprocess.run(['docker', *command], stdout=subprocess.DEVNULL, check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--image', default=IMAGE)
    parser.add_argument('--port', type=int, default=8080)
    args = parser.parse_args()
    walk = Walk(args.port)
    start = time.monotonic()
    for title, part in (('On the computer', on_the_computer),
                        ('In one container', in_one_container)):
        print(f'\n{title}, {args.image}')
        with tempfile.TemporaryDirectory(prefix='fu-walk-') as folder:
            copy = pathlib.Path(folder, 'first-evening')
            shutil.copytree(QUEST, copy)
            os.chmod(folder, 0o755)
            part(walk, copy, args.image)
    print(f"\n{walk.wrong} steps went another way, "
          f'{time.monotonic() - start:.0f} seconds.')
    return 1 if walk.wrong else 0


if __name__ == '__main__':
    sys.exit(main())
