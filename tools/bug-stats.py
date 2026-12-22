#!/usr/bin/env python3
"""Count bug fixes of FreeUnit in a way that another person can repeat.

Usage:
    bug-stats.py fetch -s CHECKOUT -c CONFIG -o SNAPSHOT
    bug-stats.py build -c CONFIG -i SNAPSHOT -o OUTDIR

"fetch" reads git and the GitHub REST API (through `gh api`) and writes one JSON
snapshot. It is the only step that uses the network. "build" reads the snapshot
and the label files and writes CSV tables. It has no clock and no network, so
the same inputs give the same bytes.

A person or a model decides if a commit fixes a bug, its class and its
component. Those decisions are in the label files, one line for each commit or
pull request. "build" stops with a list when a commit or a pull request has no
label, so a new one can not be left out silently.

The method, the classes and the files are described in docs/bug-statistics.md.
"""

import argparse
import collections
import csv
import json
import os
import subprocess
import sys

CLASSES = ('logic', 'errorpath', 'leak', 'race', 'parsing', 'lifetime',
           'bounds', 'config', 'trust')
COMPONENTS = ('http', 'lang-module', 'router', 'port-ipc', 'libunit', 'process',
              'conf-controller', 'other', 'tls', 'wasm')
KINDS = ('bug', 'feature', 'internal', 'deps', 'ci', 'test', 'docs')


def die(msg):
    sys.exit(f'bug-stats: {msg}')


def run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def api(path):
    return json.loads(run('gh', 'api', path))


def pages(path):
    """Read all pages by number: `gh --paginate` can stop early without an error."""
    out, n = [], 1
    while True:
        part = api(f'{path}{"&" if "?" in path else "?"}per_page=100&page={n}')
        part = part.get('check_runs', part) if isinstance(part, dict) else part
        out += part
        if len(part) < 100:
            return out
        n += 1


def read_csv(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def write_csv(path, header, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)


def load_config(path):
    with open(path, encoding='utf-8') as f:
        conf = json.load(f)
    here = os.path.dirname(os.path.abspath(path))
    for key in ('commit_labels', 'pr_labels', 'history'):
        conf[key] = os.path.join(here, conf[key])
    return conf


def fetch(args):
    conf = load_config(args.config)
    repo = f'repos/{conf["repo"]}'

    def git(*cmd):
        return run('git', '-C', args.source, *cmd)

    cand = api(f'{repo}/pulls/{conf["release_pr"]}')
    git('fetch', '-q', f'https://github.com/{conf["repo"]}.git',
        conf['branch'], conf['release_branch'],
        f'refs/pull/{conf["release_pr"]}/head')
    heads = [line.split()[0] for line in
             open(git('rev-parse', '--path-format=absolute', '--git-path',
                      'FETCH_HEAD').strip(), encoding='utf-8')]
    master, base, head = heads
    if git('rev-parse', '--is-shallow-repository').strip() == 'true':
        die('the checkout is shallow; run git fetch --unshallow first')

    commits = []
    for line in git('log', '--no-merges', f'--since={conf["since"]}',
                    '--format=%H%x09%cI%x09%s', master).splitlines():
        sha, date, subject = line.split('\t', 2)
        prs = [p['number'] for p in api(f'{repo}/commits/{sha}/pulls')
               if p['base']['ref'] == conf['branch'] and p['merged_at']]
        commits.append({'sha': sha, 'date': date, 'subject': subject,
                        'pr': min(prs) if prs else None})

    picked = []
    for line in git('log', '--format=%B', f'{base}..{head}').splitlines():
        if line.startswith('(cherry picked from commit '):
            picked.append(line.split()[-1].rstrip(')'))

    issues = pages(f'{repo}/issues?state=all&milestone={conf["milestone"]}')
    wanted = {i['number'] for i in issues if 'pull_request' in i}
    wanted |= {int(r['pr']) for r in read_csv(conf['pr_labels'])}
    wanted.discard(conf['release_pr'])
    prs = {}
    for number in sorted(wanted):
        p = api(f'{repo}/pulls/{number}')
        prs[number] = {'title': p['title'], 'state': p['state'],
                       'merged': p['merged'], 'base': p['base']['ref'],
                       'mergeable_state': p['mergeable_state'],
                       'merge_commit_sha': p['merge_commit_sha']}

    checks = collections.Counter(
        c['conclusion'] or 'pending'
        for c in pages(f'{repo}/commits/{head}/check-runs'))
    snap = {
        'taken_at': run('date', '-u', '+%Y-%m-%dT%H:%M:%SZ').strip(),
        'heads': {'master': master, 'release_branch': base, 'candidate': head},
        'candidate': {'pr': conf['release_pr'], 'draft': cand['draft'],
                      'state': cand['state'], 'merged': cand['merged'],
                      'commits': len(git('rev-list',
                                         f'{base}..{head}').split())},
        'checks': dict(sorted(checks.items())),
        'milestone': [{'number': i['number'], 'state': i['state'],
                       'title': i['title'], 'is_pr': 'pull_request' in i}
                      for i in sorted(issues, key=lambda i: i['number'])],
        'commits': commits, 'picked': picked, 'prs': prs}
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(snap, f, indent=1, ensure_ascii=False)
        f.write('\n')


def check_label(where, kind, component, klass):
    if kind not in KINDS:
        die(f'{where}: unknown kind "{kind}"')
    if kind != 'bug':
        return
    if component not in COMPONENTS + ('several',):
        die(f'{where}: unknown component "{component}"')
    if klass not in CLASSES + ('several',):
        die(f'{where}: unknown class "{klass}"')


def open_count(number, r):
    """The bugs of an open pull request: 1, or the number in open_bugs."""
    count = r['open_bugs']
    if r['kind'] != 'bug':
        if count:
            die(f'PR {number}: open_bugs is only for the kind "bug"')
        return 0
    if count and not count.isdigit():
        die(f'PR {number}: open_bugs "{count}" is not a number')
    return int(count or 1)


def build(args):
    conf = load_config(args.config)
    with open(args.input, encoding='utf-8') as f:
        snap = json.load(f)
    clabels = {r['commit']: r for r in read_csv(conf['commit_labels'])}
    plabels = {int(r['pr']): r for r in read_csv(conf['pr_labels'])}
    for sha, r in clabels.items():
        check_label(sha, r['kind'], r['component'], r['class'])
        if 'several' in (r['component'], r['class']):
            die(f'{sha}: a commit has one component and one class')
    for number, r in plabels.items():
        check_label(f'PR {number}', r['kind'], r['component'], r['class'])

    missing = [f'commit {c["sha"][:8]} {c["subject"]}' for c in snap['commits']
               if c['sha'][:8] not in clabels]
    missing += [f'PR {n} {p["title"]}' for n, p in snap['prs'].items()
                if int(n) not in plabels and p['base'] == conf['branch']
                and (p['merged'] or p['state'] == 'open')]
    if missing:
        die('no label for:\n  ' + '\n  '.join(missing))

    picked = set(snap['picked'])
    matrix, months = collections.Counter(), collections.Counter()
    years, process = collections.Counter(), {}
    for r in read_csv(conf['history']):
        n = int(r['count'])
        if r['table'] == 'matrix':
            matrix[r['a'], r['b']] += n
        elif r['table'] == 'year':
            years[r['a'], r['b']] += n
        elif r['table'] == 'month':
            months[r['a']] += n
        elif r['table'] == 'process':
            process[r['a']] = r['b']
        elif r['table'] == 'commits':
            read = n
        else:
            die(f'unknown history table "{r["table"]}"')
    if sum(matrix.values()) != sum(years.values()):
        die('the history tables have different totals')

    fixes, on_branch, bugs_of = 0, 0, collections.Counter()
    pr_picked = set()
    for c in snap['commits']:
        r = clabels[c['sha'][:8]]
        if c['sha'] in picked:
            pr_picked.add(c['pr'])
        if r['kind'] != 'bug':
            continue
        fixes += 1
        on_branch += c['sha'] in picked
        bugs_of[c['pr']] += 1
        matrix[r['component'], r['class']] += 1
        months[c['date'][:7]] += 1
        years[c['date'][:4], 'freeunit'] += 1

    rows, open_bugs, conflicts = [], 0, []
    for number, r in plabels.items():
        p = snap['prs'][str(number)]
        if p['merged']:
            state, bugs = 'merged', bugs_of[number]
        elif p['state'] == 'open':
            state = 'conflict' if p['mergeable_state'] == 'dirty' else 'open'
            bugs = open_count(number, r)
            open_bugs += bugs
            if state == 'conflict':
                conflicts.append(number)
        else:
            continue
        if state == 'merged' and (bugs > 0) != (r['kind'] == 'bug'):
            die(f'PR {number}: kind is "{r["kind"]}", but its commits have '
                f'{bugs} bugs')
        there = number in pr_picked or p['merge_commit_sha'] in picked
        branch = 'yes' if there else r['other_way'] or 'no'
        rows.append((number, r['title'], r['kind'], r['component'], r['class'],
                     r['found'], state, branch, bugs))
    listed = sum(r[8] for r in rows if r[6] == 'merged')
    if listed != fixes:
        die(f'{fixes} fixes in the commits, {listed} in the pull requests')

    out = args.output
    os.makedirs(out, exist_ok=True)
    total = lambda i: collections.Counter(
        {k: sum(n for key, n in matrix.items() if key[i] == k)
         for k in {key[i] for key in matrix}})
    ranked = lambda c: sorted(c.items(), key=lambda x: (-x[1], x[0]))
    write_csv(f'{out}/bug_class.csv', ('class', 'count'), ranked(total(1)))
    write_csv(f'{out}/bug_component.csv', ('component', 'count'),
              ranked(total(0)))
    write_csv(f'{out}/bug_matrix.csv', ('component', 'class', 'count', 'process'),
              [(a, b, n, process[a]) for (a, b), n in sorted(matrix.items())])
    write_csv(f'{out}/bug_year.csv', ('year', 'era', 'count'),
              [(a, b, n) for (a, b), n in sorted(years.items())])
    now = snap['taken_at'][:7]
    months[now] += 0
    write_csv(f'{out}/bug_month.csv', ('month', 'count', 'open'),
              [(m, n, open_bugs if m == now else 0)
               for m, n in sorted(months.items())])
    write_csv(f'{out}/release_prs.csv',
              ('pr', 'title', 'kind', 'component', 'class', 'found', 'state',
               'on_branch', 'bugs'), rows)

    checks = collections.Counter(snap['checks'])
    skipped = checks.pop('skipped', 0) + checks.pop('neutral', 0)
    passed, all_checks = checks['success'], sum(checks.values())
    waiting = [i for i in snap['milestone'] if i['state'] == 'open'
               and i['number'] != snap['candidate']['pr']]
    write_csv(f'{out}/release_facts.csv', ('key', 'value', 'note'), [
        ('commits_classified', read + len(snap['commits']),
         f'{len(snap["commits"])} on master since {conf["since"][:10]}'),
        ('code_defects', sum(matrix.values()),
         f'{fixes} on master since {conf["since"][:10]}'),
        ('rel_bugs_on_branch', on_branch, 'fixing commits picked with -x'),
        ('rel_bugs_open', open_bugs, 'bugs fixed in open pull requests'),
        ('rel_commits', snap['candidate']['commits'],
         f'candidate {snap["heads"]["candidate"][:8]} over '
         f'{conf["release_branch"]}'),
        ('rel_milestone_open', len(waiting),
         f'without the candidate, PR {snap["candidate"]["pr"]}'),
        ('rel_checks_passed', passed, f'taken at {snap["taken_at"]}'),
        ('rel_checks_total', all_checks, f'{skipped} skipped not counted'),
        ('rel_checks_pending', checks['pending'], ''),
    ])
    print(f'{sum(matrix.values())} defects, {fixes} since {conf["since"][:10]}, '
          f'{on_branch} on the candidate, {open_bugs} open; '
          f'checks {passed} of {all_checks} passed, {checks["pending"]} pending; '
          f'conflicts: {conflicts}')


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    f = sub.add_parser('fetch', help='read git and GitHub into a snapshot')
    f.add_argument('-s', '--source', required=True, help='full server checkout')
    f.add_argument('-c', '--config', required=True)
    f.add_argument('-o', '--output', required=True)
    f.set_defaults(func=fetch)
    b = sub.add_parser('build', help='make the tables from a snapshot')
    b.add_argument('-c', '--config', required=True)
    b.add_argument('-i', '--input', required=True)
    b.add_argument('-o', '--output', required=True)
    b.set_defaults(func=build)
    args = p.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
