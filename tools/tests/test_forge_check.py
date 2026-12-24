"""Tests of tools/forge-check.py with a real git repository in a temporary folder."""
import contextlib
import copy
import importlib.util
import io
import json
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('forge_check', ROOT / 'tools/forge-check.py')
forge_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(forge_check)
LISTING = json.loads((ROOT / 'quests/your-machine/jobs.json').read_text(encoding='utf-8'))
ONE = LISTING['jobs'][0]


def record(**more):
    made = {'format': 'fu-result/1', 'job': ONE['id'], 'commit': ONE['source']['commit'],
            'files': ONE['source']['files'], 'tool': LISTING['tools'][ONE['runner']]['sha256'],
            'result': dict(ONE['published']),
            'machine': {'system': 'Linux', 'arch': 'x86_64', 'with': 'java', 'threads': 2,
                        'seconds': 17.5}}
    made.update(copy.deepcopy(more))
    made.setdefault('number', forge_check.job.number(made))
    return made


class Forge(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.forge = pathlib.Path(folder.name)
        self.git('init', '-q')
        self.write('README.md', 'The forge\n')
        self.write(f"results/{ONE['id']}/first.json", forge_check.job.as_text(record()))
        self.base = self.commit()

    def git(self, *command):
        env = {'PATH': os.environ['PATH'], 'HOME': str(self.forge),
               'GIT_CONFIG_NOSYSTEM': '1',
               'GIT_AUTHOR_NAME': 'x', 'GIT_AUTHOR_EMAIL': 'x',
               'GIT_COMMITTER_NAME': 'x', 'GIT_COMMITTER_EMAIL': 'x'}
        return subprocess.run(['git', *command], cwd=self.forge, env=env, check=True,
                              stdout=subprocess.PIPE).stdout.decode().strip()

    def write(self, name, text):
        path = self.forge / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-q', '--allow-empty', '-m', 'x')
        return self.git('rev-parse', 'HEAD')

    def pull(self, author='Second-Person'):
        head = self.commit()
        return self.check(head, author)

    def check(self, head, author='Second-Person'):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = forge_check.main(['pull', str(self.forge), '--base', self.base,
                                     '--head', head, '--author', author])
        return code, said.getvalue()

    def send(self, made, name='second-person', one=ONE['id']):
        self.write(f'results/{one}/{name}.json',
                   made if isinstance(made, str) else forge_check.job.as_text(made))

    def test_a_good_result(self):
        self.send(record())
        self.assertEqual(self.pull()[0], 0)

    def test_the_same_person_again(self):
        self.write(f"results/{ONE['id']}/first.json", json.dumps(record(), indent=2))
        self.assertEqual(self.pull('First')[0], 0)

    def test_a_result_in_the_name_of_another_person(self):
        self.send(record(), name='somebody')
        self.assertEqual(self.pull()[0], 1)
        self.write(f"results/{ONE['id']}/first.json", json.dumps(record(), indent=2))
        self.assertIn('first.json: the file must have the name', self.pull()[1])

    def test_only_results_may_change(self):
        mine = self.forge / 'results' / ONE['id'] / 'second-person.json'
        for change in (lambda: self.write('README.md', 'mine\n'),
                       lambda: self.write('.github/workflows/x.yml', 'on: push\n'),
                       lambda: self.write('results/second-person.json', '{}'),
                       lambda: self.write(f"results/{ONE['id']}/x/second-person.json", '{}'),
                       lambda: self.write(f"results/{ONE['id']}/second-person.json.sh", '{}'),
                       lambda: self.write('results/a\nok/second-person.json', '{}'),
                       lambda: (self.forge / f"results/{ONE['id']}/first.json").unlink(),
                       lambda: mine.symlink_to('/etc/passwd')):
            self.git('reset', '-q', '--hard', self.base)
            self.git('clean', '-qfd')
            change()
            code, said = self.pull()
            self.assertEqual(code, 1, said)
            self.assertIn('may be added', said)
            self.assertEqual(len(said.splitlines()), 1, said)

    def test_a_merge_that_deletes_the_file_of_another_person(self):
        # Two results were merged. The head has both merges as parents, but not
        # the file of the first one: "git diff base...head" does not show it.
        def merged(parents, *names):
            self.git('read-tree', '--empty')
            for name in names:
                self.send(record(), name=name)
                self.git('add', f"results/{ONE['id']}/{name}.json")
            tree = self.git('write-tree')
            return self.git('commit-tree', tree, '-m', 'x',
                            *(x for parent in parents for x in ('-p', parent)))
        alice = merged([self.base], 'first', 'alice')
        bob = merged([self.base], 'first', 'bob')
        one = merged([self.base, alice], 'first', 'alice')
        two = merged([one, bob], 'first', 'alice', 'bob')
        self.base = two
        code, said = self.check(merged([bob, one], 'first', 'bob', 'second-person'))
        self.assertEqual(code, 1, said)
        self.assertIn('alice.json', said)

    def test_a_pull_request_that_does_not_merge(self):
        self.send(record(), name='first')
        self.git('checkout', '-q', '--orphan', 'other')
        self.git('rm', '-rqf', '.')
        self.send(record())
        self.assertIn('does not merge', self.pull()[1])

    def test_the_branch_moved_on(self):
        self.send(record(), name='third')
        newer = self.commit()
        self.git('reset', '-q', '--hard', self.base)
        self.send(record())
        head = self.commit()
        self.base = newer
        self.assertEqual(self.check(head)[0], 0)

    def test_an_empty_pull_request(self):
        self.assertEqual(self.pull()[0], 1)

    def test_no_text_of_a_stranger_gets_in(self):
        machine = record()['machine']
        files = dict(ONE['source']['files'], evil='x')
        for bad in (dict(record(), note='hello'), {}, [], 'null', '{', 'x' * 5000,
                    '[' * 3000, '{"format": "hello", ' + json.dumps(record())[1:],
                    record(format='x'), record(job='x'), record(commit='x'), record(files=files),
                    record(tool='x'), record(result={'verdict': 'hello', 'states': None}),
                    record(result={'verdict': 'holds', 'states': '5'}),
                    record(result={'verdict': 'holds', 'states': True}),
                    record(result={'verdict': 'holds', 'states': None}),
                    record(result={'verdict': 'broken', 'states': 5}),
                    record(result=dict(ONE['published'], note='hello')),
                    record(machine=dict(machine, system='My own computer')),
                    record(machine=dict(machine, arch='x86 <b>')),
                    record(machine=dict(machine, arch='x\n')),
                    record(machine=dict(machine, arch='buy_pills')),
                    record(machine={**machine, 'with': 'podman'}),
                    forge_check.job.as_text(record()) + '\n' * 5000,
                    json.dumps(record()),
                    forge_check.job.as_text(record()).replace('17.5', '17.50000001234000'),
                    forge_check.job.as_text(record()).replace('17.5', '17.500'),
                    record(machine=dict(machine, threads=0)),
                    record(machine=dict(machine, seconds='1')),
                    record(machine=dict(machine, seconds=float('nan'))),
                    record(machine=dict(machine, owner='me')), record(machine=None),
                    record(number='0' * 16), record(number=None)):
            self.git('reset', '-q', '--hard', self.base)
            self.send(bad)
            code, said = self.pull()
            self.assertEqual(code, 1, bad)
            self.assertNotIn('hello', said)

    def test_an_unknown_job(self):
        self.send(record(job='other'), one='other')
        self.assertIn('no job "other"', self.pull()[1])

    def test_another_result_than_ours_is_welcome(self):
        # A different result is what we look for; a person decides about it.
        self.send(record(result={'verdict': 'broken', 'states': None}))
        self.assertEqual(self.pull()[0], 0)
        self.assertIn('differs, look at it', forge_check.table(self.forge, LISTING))
        (self.forge / f"results/{ONE['id']}/first.json").unlink()
        self.assertIn('differs, look at it', forge_check.table(self.forge, LISTING))

    def test_two_people_confirm(self):
        line = next(x for x in forge_check.table(self.forge, LISTING).splitlines()
                    if ONE['id'] in x)
        self.assertIn('waits for a second person', line)
        self.send(record())
        line = next(x for x in forge_check.table(self.forge, LISTING).splitlines()
                    if ONE['id'] in x)
        self.assertIn('| first, second-person | confirmed |', line)

    def test_the_link_of_the_command_passes_the_check(self):
        # What "job send" puts into the link is what this check accepts.
        parse = forge_check.job.urllib.parse
        self.write('mine.json', json.dumps(record()))
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            args = forge_check.argparse.Namespace(file=str(self.forge / 'mine.json'),
                                                  login='Second-Person')
            forge_check.job.send(LISTING, args)
        (self.forge / 'mine.json').unlink()
        link = said.getvalue().split()[-1]
        self.assertTrue(
            link.startswith('https://github.com/freeunitorg/freeunit-harness/new/forge?'))
        self.assertLess(len(link), 4000)
        self.assertIn(json.dumps(record(), indent=2), said.getvalue())
        asked = dict(parse.parse_qsl(parse.urlsplit(link).query))
        self.write(asked['filename'], asked['value'])
        code, said = self.pull()
        self.assertEqual(code, 0, said)

    def test_no_link_for_a_wrong_name_or_file(self):
        self.write('mine.json', json.dumps(record(job='other')))
        for login in ('second-person', 'a b', '../x', '-a', 'a--b', 'x' * 40, 'ж'):
            args = forge_check.argparse.Namespace(file=str(self.forge / 'mine.json'), login=login)
            with self.assertRaises(forge_check.job.Stop) as stop:
                forge_check.job.send(LISTING, args)
            self.assertIn('not in the list' if login == 'second-person' else 'not a GitHub name',
                          str(stop.exception))


if __name__ == '__main__':
    unittest.main()
