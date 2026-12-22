#!/usr/bin/env python3
"""Find and label the bug fixes of the released history of NGINX Unit and FreeUnit.

Usage:
    bug-history.py select -s CHECKOUT -o COMMITS [--fork REV] [--release TAG]
    bug-history.py classify -i COMMITS -o LABELS [--model ID] [--limit N]
    bug-history.py score -l LABELS -r REFERENCE
    bug-history.py totals -i COMMITS -l LABELS

"select" reads git and writes one JSON line for each commit whose message
matches a keyword. "classify" sends these lines to a chat model on OpenRouter
and writes one CSV line for each commit. It costs money: use --limit first.
"score" compares labels with a reference. "totals" prints the counts. Only
"classify" uses the network, and its answers can differ between two runs.

Only commits that are in a release are selected, so an unreleased fix never
goes to an outside model. The key comes from $OPENROUTER_API_KEY, or from a
proxy that adds the Authorization header.

This is the method behind docs/bug-statistics/history.csv. The keywords and the
question are the original ones. See docs/bug-statistics.md.
"""

import argparse
import collections
import concurrent.futures
import csv
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

URL = 'https://openrouter.ai/api/v1/chat/completions'
MODEL = 'openai/gpt-5-mini'
BATCH = 30
FIELDS = ('id', 'fix', 'class', 'component', 'pattern')

KEYWORDS = re.compile(
    r'fix|bug|leak|overflow|crash|segfault|use[- ]after|double[- ]free|race|'
    r'deadlock|CVE|uninitiali|regress|incorrect|wrong|invalid|missing|NULL|'
    r'stall|hang|corrupt|underflow|out[- ]of[- ]bounds|dangling|infinite', re.I)

# A fix of one of these classes is a defect of the code. The classes build,
# test, docs and other are not.
DEFECTS = ('logic', 'errorpath', 'leak', 'race', 'parsing', 'lifetime',
           'bounds', 'config', 'trust')
COMPONENTS = ('http', 'lang-module', 'router', 'port-ipc', 'libunit', 'process',
              'conf-controller', 'other', 'tls', 'wasm')
# The model does not keep to the list of components.
ALIASES = {'h1proto': 'http', 'h1p': 'http', 'websocket': 'http',
           'proxy': 'http', 'isolation': 'process'}

QUESTION = '''\
You classify commits of a C web/application server (NGINX Unit / FreeUnit). \
For each commit decide if it FIXES a defect (fix:true) or is something else \
(feature, refactor, docs, version bump, test-only, CI-only: fix:false). \
For a fix give:
class (one of): lifetime = use-after-free / double free / dangling pointer / \
wrong ownership; leak = memory, fd or reference leak; bounds = buffer or \
integer overflow, out-of-range, off-by-one; parsing = malformed or unexpected \
input handled wrongly (HTTP, config JSON, headers); race = concurrency, \
ordering, timer, process-death or lifecycle bug; errorpath = missing or wrong \
cleanup or check on an error or allocation-failure path, unchecked return \
value; logic = wrong result or protocol behaviour; config = configuration/API \
validation or reconfiguration bug; trust = privilege, ownership, isolation or \
injection problem; build = build, portability or toolchain; test = test fix; \
docs; other.
component (one of): router, http (h1/h2/proxy/static/compression), port-ipc \
(ports, shared memory, queues), libunit, lang-module \
(python/php/java/node/ruby/perl/go), conf-controller, tls, process \
(main/runtime/isolation/cgroups), wasm, build-ci, test, docs, other.
sev: security (an attacker, a hostile peer or a malformed request can reach \
it), crash, leak, wrong (wrong result), robust (hardening, rare), minor.
pattern: at most 8 words naming the underlying defect pattern in general terms \
(for example 'error path frees twice', 'timer not disarmed on close').
Judge from the subject, the body and the file names only. Answer with ONE JSON \
array on the last line, one object per commit in order: \
{"id":"<id>","fix":true|false,"class":"..","component":"..","sev":"..",\
"pattern":".."} ; for fix:false give only id and fix.'''


def die(msg):
    sys.exit(f'bug-history: {msg}')


def git(src, *args):
    p = subprocess.run(('git', '-C', src) + args, capture_output=True, text=True,
                       errors='replace')
    if p.returncode:
        die(f'git {args[0]}: {p.stderr.strip()}')
    return p.stdout


def read_jsonl(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(line) for line in f]


def read_labels(path):
    with open(path, newline='', encoding='utf-8') as f:
        return {r['id']: r for r in csv.DictReader(f)}


def log(src, revs, era):
    """Commits without merges, newest first. The date is the AUTHOR date."""
    fmt = '%x1e%H%x1f%ad%x1f%s%x1f%b%x1f'
    out = git(src, 'log', '--no-merges', '--date=short', '--name-only',
              f'--format={fmt}', revs, '--')
    rows = []
    for rec in out.split('\x1e')[1:]:
        sha, date, subject, body, files = rec.split('\x1f', 4)
        rows.append({'id': sha[:10], 'sha': sha, 'date': date, 'era': era,
                     'subject': subject, 'body': ' '.join(body.split())[:500],
                     'files': [f for f in files.split('\n') if f][:12]})
    return rows


def select(a):
    released = set(git(a.source, 'rev-list', '--no-merges',
                       f'{a.fork}..{a.release}', '--').split())
    rows = log(a.source, a.fork, 'nginx')
    # Read master, not the tag: a backport must not be a second bug.
    rows += [r for r in log(a.source, f'{a.fork}..{a.master}', 'freeunit')
             if r['sha'] in released]
    eras = collections.Counter()
    with open(a.output, 'w', encoding='utf-8') as f:
        for r in rows:
            if KEYWORDS.search(r['subject']) or KEYWORDS.search(r['body']):
                eras[r['era']] += 1
                del r['sha']
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(f'{sum(eras.values())} of {len(rows)} commits: '
          f'nginx {eras["nginx"]}, freeunit {eras["freeunit"]}')


def ask(model, rows):
    lines = [f'{r["id"]} | {r["date"]} | {r["subject"][:140]} | {r["body"][:260]}'
             f' | files: {", ".join(r["files"][:6])}' for r in rows]
    prompt = (QUESTION + '\n\nCommits (id | date | subject | body | files):\n'
              + '\n'.join(lines))
    body = json.dumps({'model': model, 'max_tokens': 12000, 'temperature': 0,
                       'reasoning': {'effort': 'low'},
                       'messages': [{'role': 'user', 'content': prompt}]})
    head = {'Content-Type': 'application/json'}
    if os.environ.get('OPENROUTER_API_KEY'):
        head['Authorization'] = 'Bearer ' + os.environ['OPENROUTER_API_KEY']
    error = ''
    for attempt in range(3):
        try:
            req = urllib.request.Request(URL, body.encode(), head)
            with urllib.request.urlopen(req, timeout=240) as resp:
                d = json.load(resp)
            text = d['choices'][0]['message'].get('content') or ''
            answers = json.loads(re.search(r'\[\s*\{.*\}\s*\]', text, re.S)[0])
            return (clean(answers, {r['id'] for r in rows}),
                    d.get('usage', {}).get('cost') or 0)
        except urllib.error.HTTPError as e:
            error = f'HTTP {e.code}'
            if e.code in (400, 401, 402, 403, 404):
                break
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            error = f'{type(e).__name__}: {e}'
        time.sleep(3)
    print(f'no answer for {rows[0]["id"]}..{rows[-1]["id"]}: {error[:150]}',
          file=sys.stderr)
    return [], 0


def clean(answers, ids):
    """Keep the answers for known commits, with one spelling per component."""
    out = []
    for x in answers:
        if x.get('id') not in ids or not isinstance(x.get('fix'), bool):
            continue
        row = dict.fromkeys(FIELDS, '')
        row.update(id=x['id'], fix=int(x['fix']))
        if x['fix']:
            comp = re.split(r'[ (/]', str(x.get('component', '')).strip())[0]
            comp = ALIASES.get(comp, comp)
            row.update({'class': x.get('class', ''),
                        'component': comp if comp in COMPONENTS else 'other',
                        'pattern': x.get('pattern', '')})
        out.append(row)
    return out


def classify(a):
    rows = read_jsonl(a.input)
    new = not os.path.exists(a.output)
    done = {} if new else read_labels(a.output)
    rows = [r for r in rows if r['id'] not in done][:a.limit]
    jobs = [rows[i:i + BATCH] for i in range(0, len(rows), BATCH)]
    cost = count = 0
    with open(a.output, 'a', newline='', encoding='utf-8') as f, \
            concurrent.futures.ThreadPoolExecutor(4) as ex:
        w = csv.DictWriter(f, FIELDS, lineterminator='\n')
        if new:
            w.writeheader()
        for answers, c in ex.map(lambda job: ask(a.model, job), jobs):
            w.writerows(answers)
            f.flush()
            cost, count = cost + c, count + len(answers)
    print(f'{count} of {len(rows)} commits labelled, cost ${cost:.3f}')
    if count < len(rows):
        die('some commits have no label: run the same command again')


def defect(r):
    return r['fix'] == '1' and r['class'] in DEFECTS


def score(a):
    labels, ref = read_labels(a.labels), read_labels(a.reference)
    ids = [i for i in ref if i in labels]
    if not ids:
        die('no commit is in both files')
    both = [i for i in ids if defect(ref[i]) and defect(labels[i])]
    found = sum(defect(labels[i]) for i in ids)
    real = sum(defect(ref[i]) for i in ids)

    def same(key):
        return sum(ref[i][key] == labels[i][key] for i in both)

    print(f'commits in both files: {len(ids)} of {len(ref)}')
    print(f'recall:    {len(both)} of {real} defects of the reference')
    print(f'precision: {len(both)} of {found} defects of the labels')
    print(f'same class: {same("class")} of {len(both)}')
    print(f'same component: {same("component")} of {len(both)}')


def totals(a):
    commits, labels = read_jsonl(a.input), read_labels(a.labels)
    missing = [r['id'] for r in commits if r['id'] not in labels]
    if missing:
        die(f'{len(missing)} commits have no label, first {missing[0]}')
    tables = collections.defaultdict(collections.Counter)
    for c in commits:
        r = labels[c['id']]
        if defect(r):
            tables['matrix'][r['component'], r['class']] += 1
            tables['year'][c['date'][:4], c['era']] += 1
            if c['era'] == 'freeunit':
                tables['month'][c['date'][:7], ''] += 1
    w = csv.writer(sys.stdout, lineterminator='\n')
    w.writerow(('table', 'a', 'b', 'count'))
    w.writerow(('commits', '', '', len(commits)))
    for name in ('matrix', 'year', 'month'):
        w.writerows((name, *k, n) for k, n in sorted(tables[name].items()))


def main():
    p = argparse.ArgumentParser(description='Label the bug fixes of the released history.')
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('select')
    s.add_argument('-s', '--source', required=True)
    s.add_argument('-o', '--output', required=True)
    s.add_argument('--fork', default='76b39e92')
    s.add_argument('--release', default='1.37.3')
    s.add_argument('--master', default='origin/master')
    s.set_defaults(func=select)
    s = sub.add_parser('classify')
    s.add_argument('-i', '--input', required=True)
    s.add_argument('-o', '--output', required=True)
    s.add_argument('--model', default=MODEL)
    s.add_argument('--limit', type=int)
    s.set_defaults(func=classify)
    s = sub.add_parser('score')
    s.add_argument('-l', '--labels', required=True)
    s.add_argument('-r', '--reference', required=True)
    s.set_defaults(func=score)
    s = sub.add_parser('totals')
    s.add_argument('-i', '--input', required=True)
    s.add_argument('-l', '--labels', required=True)
    s.set_defaults(func=totals)
    a = p.parse_args()
    a.func(a)


if __name__ == '__main__':
    main()
