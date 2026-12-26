"""Tests of quests/your-machine/job. No network, no Java, no Docker.

README.md there makes promises to the person whose computer does the work. The
tests of the class Promise hold them.
"""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock

PATH = pathlib.Path(__file__).resolve().parents[2] / 'quests/your-machine/job'
loader = importlib.machinery.SourceFileLoader('quest_job', str(PATH))
job = importlib.util.module_from_spec(importlib.util.spec_from_loader('quest_job', loader))
loader.exec_module(job)
LISTING = json.loads((PATH.parent / 'jobs.json').read_text(encoding='utf-8'))
DONE = '{} states generated, {} distinct states found, {} states left on queue.\n'


def record(states=115550, seconds=1.0):
    made = {'format': 'fu-result/1', 'job': 'j', 'commit': 'c', 'files': {'a': '1'},
            'tool': 't', 'result': {'verdict': 'holds', 'states': states},
            'machine': {'seconds': seconds}}
    made['number'] = job.number(made)
    return made


class Look(unittest.TestCase):
    def test_java_version(self):
        for text, major in (('openjdk version "21.0.13" 2026-11-17', 21),
                            ('java version "1.8.0_402"', 8),
                            ('openjdk version "25" 2025-09-16', 25), (None, None)):
            self.assertEqual(job.java_version(text), major)

    def test_ways(self):
        one, tools = LISTING['jobs'][0], LISTING['tools']
        for java, docker, ways in ((21, 'ready', ['java', 'docker']), (8, None, []),
                                   (None, 'stopped', []), (None, 'ready', ['docker'])):
            self.assertEqual(job.ways(one, tools, {'java': java, 'docker': docker}), ways)

    def test_every_job_has_a_tool_and_full_checksums(self):
        for one in LISTING['jobs']:
            self.assertIn(one['runner'], LISTING['tools'])
            self.assertRegex(one['source']['commit'], r'^[0-9a-f]{40}$')
            for name in (one['spec'], one['config']):
                self.assertRegex(one['source']['files'][name], r'^[0-9a-f]{64}$')


class Result(unittest.TestCase):
    def test_holds(self):
        text = DONE.format(1, 1, 5) + DONE.format(370742, 115550, 0)
        self.assertEqual(job.tlc_result(0, text), {'verdict': 'holds', 'states': 115550})

    def test_broken_has_no_count(self):
        self.assertEqual(job.tlc_result(12, DONE.format(9, 7, 3)),
                         {'verdict': 'broken', 'states': None})

    def test_unfinished_is_no_result(self):
        for code, text in ((0, DONE.format(9, 7, 3)), (0, ''), (1, DONE.format(9, 7, 0)),
                           (-9, '')):
            with self.assertRaises(job.Stop):
                job.tlc_result(code, text)

    def test_wrong_checksum_is_not_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder, 'x')
            with mock.patch.object(job.urllib.request, 'urlopen',
                                   return_value=io.BytesIO(b'other')):
                with self.assertRaises(job.Stop):
                    job.fetch('https://example.org/x', job.digest(b'right'), target)
            self.assertFalse(target.exists())

    def test_a_changed_file_in_the_cache_is_not_used(self):
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder, 'x')
            target.write_bytes(b'changed')
            with mock.patch.object(job.urllib.request, 'urlopen',
                                   return_value=io.BytesIO(b'right')):
                job.fetch('https://example.org/x', job.digest(b'right'), target)
            self.assertEqual(target.read_bytes(), b'right')

    def test_missing_certificates_get_a_hint(self):
        error = job.urllib.error.URLError('[SSL: CERTIFICATE_VERIFY_FAILED] failed')
        with mock.patch.object(job.urllib.request, 'urlopen', side_effect=error):
            with self.assertRaisesRegex(job.Stop, 'Install Certificates'):
                job.fetch('https://example.org/x', '0', pathlib.Path('no-such-file'))


def quiet(function, *args, answer=None):
    """The exit code of function and everything it printed."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said), \
            mock.patch('builtins.input', return_value=answer):
        return function(*args), said.getvalue()


class Promise(unittest.TestCase):
    """Run main() for a job, with everything outside the program replaced."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.here = pathlib.Path(folder.name, 'your-machine')
        self.here.mkdir()
        listing = (PATH.parent / 'jobs.json').read_text(encoding='utf-8')
        (self.here / 'jobs.json').write_text(listing, encoding='utf-8')
        self.job = LISTING['jobs'][0]
        self.code, self.text = 0, DONE.format(370742, 115550, 0)
        self.calls, self.asked = [], []
        self.have = {'java': 21, 'docker': 'ready'}
        self.cpus = '64'
        for target, name, new in (
                (job, 'HERE', self.here), (job, 'look', lambda: self.have),
                (job, 'fetch', self.fetch), (job, 'output', self.output),
                (job.subprocess, 'run', self.start), (job.os, 'cpu_count', lambda: 8)):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)

    def fetch(self, url, sha256, target):
        self.asked.append((url, sha256))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b'')

    def output(self, *command):
        self.calls.append(command)
        return self.cpus if '{{.NCPU}}' in command else 'there'

    def start(self, command, **more):
        self.command, self.more = command, more
        return job.subprocess.CompletedProcess(command, self.code, self.text.encode())

    def main(self, *args, answer=None):
        return quiet(job.main, ['run', self.job['id'], *args], answer=answer)

    def results(self):
        return list((self.here / 'results').glob('*'))

    def test_starts_only_after_a_yes(self):
        for answer in ('', 'n', 'no', 'maybe', 'ja'):
            self.assertEqual(self.main(answer=answer)[0], 0)
        self.assertFalse(hasattr(self, 'command'))
        self.assertEqual((self.asked, self.results()), ([], []))
        self.main(answer='y')
        self.assertEqual(self.command[0], 'java')

    def test_only_jobs_of_the_list(self):
        code, said = quiet(job.main, ['run', 'something-else', '--yes'])
        self.assertEqual(code, 2)
        self.assertIn('something-else', said)
        self.assertFalse(hasattr(self, 'command'))

    def test_downloads_only_what_the_list_names(self):
        self.main('--yes')
        source, tool = self.job['source'], LISTING['tools']['tlc']
        base = f"https://raw.githubusercontent.com/{source['repo']}/{source['commit']}/"
        self.assertEqual(self.asked, [
            (f"{base}{source['folder']}/{name}", checksum)
            for name, checksum in source['files'].items()] + [(tool['url'], tool['sha256'])])

    def test_container_is_closed(self):
        self.main('--yes', '--with', 'docker')
        line = ' '.join(self.command)
        for flag in ('--rm', '--network none', '--read-only', '--cap-drop ALL',
                     '--security-opt no-new-privileges', '--pids-limit 200',
                     '--memory 2560m', '--cpus 4', '-Xmx1024m'):
            self.assertIn(f' {flag} ', line)
        folders = [b for a, b in zip(self.command, self.command[1:]) if a in ('-v', '--mount')]
        self.assertEqual(len(folders), 1)
        self.assertRegex(folders[0], r'fu-job-[^/]*:/job:ro$')
        self.assertIn('@sha256:', LISTING['tools']['tlc']['image'])

    def test_container_is_removed_in_the_end(self):
        self.main('--yes', '--with', 'docker')
        name = self.command[self.command.index('--name') + 1]
        self.assertIn(('docker', 'rm', '-f', name), self.calls)

    def test_no_more_threads_than_docker_has(self):
        self.cpus = '2\n'
        self.main('--yes', '--with', 'docker', '--threads', '9')
        self.assertEqual(self.command[self.command.index('--cpus') + 1], '2')
        self.assertEqual(self.command[self.command.index('-workers') + 1], '2')

    def test_java_has_limits_and_another_home(self):
        # With the real home TLC may find a permission there to send statistics.
        self.main('--yes', '--with', 'java')
        self.assertIn('-Xmx1024m', self.command)
        self.assertIn(f"-Duser.home={self.more['cwd']}", self.command)
        self.assertEqual(self.more['timeout'], self.job['limits']['minutes'] * 60)

    def test_no_secret_goes_to_the_job(self):
        with mock.patch.dict(job.os.environ, {'MY_API_KEY': 'secret'}):
            self.main('--yes')
        self.assertIn('PATH', self.more['env'])
        self.assertNotIn('MY_API_KEY', self.more['env'])

    def test_too_long_is_no_result(self):
        with mock.patch.object(job.subprocess, 'run',
                               side_effect=job.subprocess.TimeoutExpired('java', 1)):
            code, said = self.main('--yes')
        self.assertEqual((code, self.results()), (2, []))
        self.assertIn('10 minutes', said)

    def test_result_says_nothing_about_the_person(self):
        self.assertEqual(self.main('--yes')[0], 0)
        made = json.loads(self.results()[0].read_text(encoding='utf-8'))
        self.assertEqual(set(made), {'format', 'job', 'commit', 'files', 'tool', 'result',
                                     'machine', 'number'})
        self.assertEqual(set(made['machine']), {'system', 'arch', 'with', 'threads', 'seconds'})
        self.assertEqual(made['number'], 'f73ee82bb35f7bb3')

    def test_another_result_than_ours_is_told(self):
        self.text = DONE.format(9, 7, 0)
        code, said = self.main('--yes')
        self.assertEqual(code, 1)
        self.assertIn('NOT the result we published', said)
        self.code = 12
        self.assertEqual(self.main('--yes')[0], 1)

    def test_an_old_bug_must_be_found(self):
        self.job = next(j for j in LISTING['jobs'] if j['published']['verdict'] == 'broken')
        self.assertEqual(self.main('--yes')[0], 1)
        self.code = 12
        self.assertEqual(self.main('--yes')[0], 0)

    def test_a_folder_that_cannot_be_written(self):
        (self.here / 'results').write_text('a file, not a folder', encoding='utf-8')
        code, said = self.main('--yes')
        self.assertEqual(code, 2)
        self.assertIn('Cannot use', said)
        self.assertFalse(hasattr(self, 'command'))


class Compare(unittest.TestCase):
    def compare(self, *records):
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for i, one in enumerate(records):
                paths.append(str(pathlib.Path(folder, f'{i}.json')))
                pathlib.Path(paths[-1]).write_text(json.dumps(one), encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                return job.main(['compare', *paths])

    def test_same_result_on_another_machine(self):
        self.assertEqual(self.compare(record(), record(seconds=99)), 0)

    def test_different_result(self):
        self.assertEqual(self.compare(record(), record(states=3)), 1)

    def test_changed_file(self):
        changed = record()
        changed['result']['states'] = 3
        self.assertEqual(self.compare(record(), changed), 2)

    def test_another_job(self):
        other = record()
        other['commit'] = 'd'
        other['number'] = job.number(other)
        self.assertEqual(self.compare(record(), other), 2)


if __name__ == '__main__':
    unittest.main()
