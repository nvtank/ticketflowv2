#!/usr/bin/env python3
"""Select CI work conservatively and enforce the required aggregate check."""
import argparse
import json
import os
from pathlib import PurePosixPath
import re
import subprocess


def documentation_only(paths):
    """Only prose and documentation images can bypass application checks."""
    def documentation(path):
        file = PurePosixPath(path)
        if not file.parts:
            return False
        if len(file.parts) == 1:
            return file.suffix.lower() == '.md'
        return file.parts[0] == 'docs' and file.suffix.lower() in {'.md', '.png', '.jpg', '.jpeg', '.webp', '.svg'}

    return bool(paths) and all(documentation(path) for path in paths)


def changed_paths(base, head, event):
    # Missing refs, initial pushes and unusual events must run the full pipeline.
    if not all(re.fullmatch(r'[0-9a-f]{40}', value or '') and value != '0' * 40 for value in (base, head)):
        return []
    if event == 'pull_request':
        base = subprocess.check_output(['git', 'merge-base', base, head], text=True).strip()
    raw = subprocess.check_output(
        ['git', 'diff', '--no-renames', '--name-only', '-z', base, head],
    ).decode()
    return raw.split('\0')[:-1]


def validate_results(needs):
    for name in ('changes', 'checks'):
        if needs.get(name, {}).get('result') != 'success':
            raise ValueError(f'{name} did not succeed')
    application = needs['changes'].get('outputs', {}).get('application')
    if application not in ('true', 'false'):
        raise ValueError('Missing application classification')
    expected = 'success' if application == 'true' else 'skipped'
    for name in ('browser', 'staging', 'evidence'):
        actual = needs.get(name, {}).get('result')
        if actual != expected:
            raise ValueError(f'{name}: expected {expected}, got {actual}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('changes', 'quality'))
    args = parser.parse_args()
    if args.action == 'quality':
        validate_results(json.loads(os.environ['CI_NEEDS']))
        print('All required CI jobs passed; documentation-only skips were checked explicitly.')
        return
    try:
        paths = changed_paths(os.environ.get('CI_BASE_SHA'), os.environ.get('CI_HEAD_SHA'),
                              os.environ.get('CI_EVENT'))
    except (subprocess.CalledProcessError, UnicodeError):
        paths = []
    application = not documentation_only(paths)
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        output.write(f'application={str(application).lower()}\n')
    print('Full application checks required.' if application else 'Documentation-only: application checks omitted.')


if __name__ == '__main__':
    main()
