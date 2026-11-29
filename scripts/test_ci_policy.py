import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from ci_policy import changed_paths, documentation_only, validate_results


def results(application=True):
    return {
        'changes': {'result': 'success', 'outputs': {'application': str(application).lower()}},
        'checks': {'result': 'success'},
        **{name: {'result': 'success' if application else 'skipped'}
           for name in ('browser', 'staging', 'evidence')},
    }


class CiPolicyTests(unittest.TestCase):
    def test_only_prose_and_documentation_images_can_skip_application_checks(self):
        self.assertTrue(documentation_only(['README.md', 'docs/operations/CI.md', 'docs/project/burndown.svg']))
        for paths in ([], [''], ['docs/project/current-assignments.json'], ['docs/example.py'],
                      ['apps/web/src/page.tsx'], ['.github/workflows/ci.yml'], ['pnpm-lock.yaml'],
                      ['scripts/ci_policy.py'], ['README.md', 'infrastructure/Dockerfile']):
            with self.subTest(paths=paths):
                self.assertFalse(documentation_only(paths))

    def test_missing_and_initial_push_refs_do_not_classify_as_documentation(self):
        for base in (None, '', '0' * 40, 'not-a-sha'):
            self.assertEqual(changed_paths(base, 'a' * 40, 'push'), [])

    def test_git_diff_uses_pr_merge_base_and_includes_both_sides_of_renames(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', '-C', directory, *args], text=True).strip()
            git('init', '--quiet')
            git('config', 'user.name', 'CI policy test fixture')
            git('config', 'user.email', 'ci-fixture@example.test')
            (root / 'README.md').write_text('documentation')
            git('add', '.')
            git('commit', '--quiet', '-m', 'fixture baseline')
            base = git('rev-parse', 'HEAD')
            git('switch', '--quiet', '-c', 'docs')
            (root / 'README.md').write_text('updated documentation')
            git('commit', '--quiet', '-am', 'fixture docs update')
            head = git('rev-parse', 'HEAD')
            git('switch', '--quiet', '--detach', base)
            (root / 'application.py').write_text('print(1)')
            git('add', '.')
            git('commit', '--quiet', '-m', 'fixture independent base update')
            updated_base = git('rev-parse', 'HEAD')
            # The PR is docs-only even when main gained an unrelated code file.
            command = ['python3', '-c',
                       'from ci_policy import changed_paths; import json,sys; print(json.dumps(changed_paths(*sys.argv[1:])))',
                       updated_base, head, 'pull_request']
            env = {**os.environ, 'PYTHONPATH': str(Path(__file__).resolve().parent)}
            paths = json.loads(subprocess.check_output(command, cwd=root, env=env, text=True))
            self.assertEqual(paths, ['README.md'])
            (root / 'application.py').rename(root / 'example.md')
            git('add', '-A')
            git('commit', '--quiet', '-m', 'fixture code renamed to docs')
            command[-3:] = [updated_base, git('rev-parse', 'HEAD'), 'push']
            paths = json.loads(subprocess.check_output(command, cwd=root, env=env, text=True))
            self.assertIn('application.py', paths)
            self.assertFalse(documentation_only(paths))

    def test_full_pipeline_requires_every_job_to_succeed(self):
        validate_results(results())
        for job in results():
            for status in ('failure', 'cancelled', 'skipped', None):
                data = results()
                data[job]['result'] = status
                with self.subTest(job=job, status=status), self.assertRaises(ValueError):
                    validate_results(data)

    def test_documentation_skips_are_allowed_only_after_successful_checks(self):
        validate_results(results(False))
        for job in ('changes', 'checks', 'browser', 'staging', 'evidence'):
            data = results(False)
            data[job]['result'] = 'failure'
            with self.subTest(job=job), self.assertRaises(ValueError):
                validate_results(data)

    def test_missing_jobs_or_classification_cannot_pass(self):
        data = results()
        del data['changes']['outputs']['application']
        with self.assertRaises(ValueError):
            validate_results(data)
        for name in results():
            data = results()
            del data[name]
            with self.subTest(job=name), self.assertRaises(ValueError):
                validate_results(data)


if __name__ == '__main__':
    unittest.main()
