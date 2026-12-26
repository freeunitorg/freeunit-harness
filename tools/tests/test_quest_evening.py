"""Tests of quests/first-evening/evening with a docker that only writes down its calls.

tools/quest-walk.py walks the same quest with a real FreeUnit.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

QUEST = pathlib.Path(__file__).resolve().parents[2] / 'quests/first-evening'
DOCKER = '''#!/bin/sh
echo "$*" >> "$STATE/calls"
case $1 in
    info) [ ! -e "$STATE/asleep" ] ;;
    inspect) [ -e "$STATE/runs" ] && echo true ;;
    run) touch "$STATE/runs" ;;
    rm) rm -f "$STATE/runs" ;;
    exec)
        case "$*" in
            *PUT*) cat > "$STATE/sent"; cat "$STATE/answer" ;;
        esac ;;
esac
'''


class Evening(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='with space ')
        self.addCleanup(folder.cleanup)
        self.state = pathlib.Path(folder.name)
        self.quest = self.state / 'quest'
        shutil.copytree(QUEST, self.quest)
        (self.state / 'bin').mkdir()
        fake = self.state / 'bin/docker'
        fake.write_text(DOCKER, encoding='utf-8')
        fake.chmod(0o755)
        self.answer('{"success": "Reconfiguration done."}')

    def answer(self, text):
        (self.state / 'answer').write_text(text, encoding='utf-8')

    def run_it(self, *args, **env):
        env = dict(os.environ, STATE=str(self.state),
                   PATH=f"{self.state / 'bin'}:{os.environ['PATH']}", **env)
        done = subprocess.run([str(self.quest / 'evening'), *args], cwd='/', env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
                              timeout=60)
        return done.returncode, done.stdout.decode()

    def calls(self, verb):
        lines = (self.state / 'calls').read_text(encoding='utf-8').splitlines()
        return [line for line in lines if line.split()[0] == verb]

    def test_start_is_closed_to_the_outside(self):
        code, said = self.run_it('start', PORT='8081')
        self.assertEqual((code, 'http://localhost:8081/' in said), (0, True))
        call, = self.calls('run')
        self.assertIn(' -p 127.0.0.1:8081:8080 ', call)
        self.assertEqual(re.findall(r'-v (.*?):(/\S+) ', call), [(str(self.quest), '/www:ro')])
        self.assertEqual((self.state / 'sent').read_bytes(),
                         (QUEST / 'configs/start.json').read_bytes())

    def test_start_without_docker(self):
        (self.state / 'asleep').touch()
        code, said = self.run_it('start')
        self.assertEqual(code, 1)
        self.assertIn('Docker does not answer', said)
        self.assertEqual(self.calls('run'), [])

    def test_second_start_changes_nothing(self):
        self.run_it('start')
        code, said = self.run_it('start')
        self.assertEqual(code, 1)
        self.assertIn('already running', said)
        self.assertEqual(len(self.calls('run')), 1)

    def test_a_refused_file(self):
        self.run_it('start')
        self.answer('{"error": "Invalid JSON."}')
        code, said = self.run_it('apply', 'configs/broken-1.json')
        self.assertEqual(code, 1)
        self.assertIn('Invalid JSON.', said)

    def test_clear_words_for_a_wrong_call(self):
        for args, words in (((), 'Usage'), (('dance',), 'Usage'), (('apply',), 'Name one file'),
                            (('apply', 'no.json'), 'no file no.json'),
                            (('apply', 'configs/start.json'), 'not running'),
                            (('show',), 'not running')):
            code, said = self.run_it(*args)
            self.assertEqual((code, words in said), (1, True), (args, said))

    def test_stop_removes_only_our_container(self):
        self.run_it('start')
        self.assertEqual(self.run_it('stop')[0], 0)
        self.assertEqual(set(self.calls('rm')), {'rm -f freeunit-first-evening'})

    def test_inside_the_container_docker_is_not_asked(self):
        for verb in ('start', 'stop'):
            code, said = self.run_it(verb, EVENING_INSIDE='1')
            self.assertEqual((code, 'already here' in said), (1, True))
        self.assertFalse((self.state / 'calls').exists())


class Files(unittest.TestCase):
    def test_each_broken_file_is_broken_in_its_own_way(self):
        def read(name):
            return json.loads((QUEST / 'configs' / name).read_text(encoding='utf-8'))
        good = read('start.json')
        with self.assertRaises(ValueError):
            read('broken-1.json')
        two, three = read('broken-2.json'), read('broken-3.json')
        self.assertEqual(two['listeners']['*:8080']['pass'], 'roads')
        self.assertEqual(two['routes'], good['routes'])
        self.assertEqual(three['routes'][0]['action']['share'], '/www/pages$uri')
        self.assertEqual(three['listeners'], good['listeners'])


if __name__ == '__main__':
    unittest.main()
