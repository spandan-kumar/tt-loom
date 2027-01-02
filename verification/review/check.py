#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare the review checkout to c14394c, the TT artifacts and the deployed files."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.request import urlopen
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCK = json.loads((HERE / 'expected.json').read_text())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source():
    # This review adds prose and reproduction tools only. Include untracked design inputs.
    names = ['src', 'test', 'examples', 'tools', 'demo', 'live', 'info.yaml', 'docs/isa.md',
             'formal', 'verification/blind', '.github/workflows']
    subprocess.run(['git', 'diff', '--exit-code', '--stat', LOCK['design'], '--', *names,
                    ':(exclude)verification/blind/README.md'], cwd=ROOT, check=True)
    added = subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard',
                                     '--', *names], cwd=ROOT, text=True)
    require(not added, 'Unexpected local inputs ' + added)
    for name, want in LOCK['pages'].items():
        require(sha((ROOT / 'demo' / (name + '.html')).read_bytes()) == want, 'Changed ' + name)
    print('PASS design, tests and demos match', LOCK['design'])


def submission(folder):
    meta = json.loads((folder / 'commit_id.json').read_text())
    require(meta['commit'] == LOCK['design'], 'Different design')
    require(meta['workflow_url'] == f"https://github.com/spandan-kumar/tt-loom/actions/runs/{LOCK['run']}",
            'Unexpected layout run')
    for path in [ROOT / 'info.yaml', *sorted((ROOT / 'src').glob('*'))]:
        if path.is_file():
            name = path.relative_to(ROOT)
            require((folder.parent / name).read_bytes() == path.read_bytes(), f'Changed input {name}')
    for suffix, key in [('v', 'netlist_sha256'), ('nom.spef', 'spef_sha256'), ('oas', 'oas_sha256')]:
        path, = folder.glob('*.' + suffix)
        require(sha(path.read_bytes()) == LOCK[key], f'Different {suffix} artifact')
    subprocess.run([sys.executable, ROOT / 'tools/physical.py', folder], check=True)
    with (folder / 'stats/metrics.csv').open(newline='') as stream:
        metrics = {row['Metric']: row['Value'] for row in csv.DictReader(stream)}
    for key, expected in LOCK['metrics'].items():
        require(float(metrics[key]) == expected, 'Different routed measurement ' + key)
    print('PASS physical inputs, netlist, extracted parasitics and layout')


def gates(path):
    root = ElementTree.parse(path).getroot()
    names = [t.attrib['classname'] + '.' + t.attrib['name'] for t in root.iter('testcase')]
    require(len(names) == 41 and sorted(names) == sorted(LOCK['tests']), 'Gate test list differs')
    require(not any(t.tag in ('failure', 'error', 'skipped') for t in root.iter()),
            'Failed or skipped test')
    print('PASS all 41 gate tests', path)


def deployed():
    pages = {'demo/' + name + '.html': value for name, value in LOCK['pages'].items()}
    pages['tinytapeout.oas'] = LOCK['oas_sha256']
    for name, want in pages.items():
        url = 'https://spandan-kumar.github.io/tt-loom/' + name
        with urlopen(url, timeout=60) as response:
            require(sha(response.read()) == want, f'Published file differs from c14394c at {url}')
        print('PASS', url)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--submission', type=Path, help='extracted tt_submission with sibling src/')
    parser.add_argument('--results', type=Path, nargs='+', help='one or more gate results.xml files')
    parser.add_argument('--published', action='store_true', help='also fetch the live demos and layout')
    args = parser.parse_args()
    source()
    if args.submission:
        submission(args.submission)
    for file in args.results or []:
        gates(file)
    if args.published:
        deployed()
