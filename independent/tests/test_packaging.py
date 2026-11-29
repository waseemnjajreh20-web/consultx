"""Acceptance and abuse cases for plugin distribution; uses no restricted source text."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from zipfile import ZipFile
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build_release import build_private, build_public
from validate_plugin import validate_archive, validate_marketplace, validate_plugin

class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.source = self.work / 'plugin'
        shutil.copytree(ROOT / 'consultx-plugin', self.source, ignore=shutil.ignore_patterns('__pycache__', 'corpus', 'private_sources'))

    def test_current_portable_and_compatibility_manifests(self):
        result = validate_plugin(self.source)
        self.assertEqual(result['plugin'], 'consultx-engineering')
        self.assertEqual(result['skills'], ['consultx-engineering'])
        self.assertEqual(validate_marketplace(ROOT.parent)['plugins'], 1)

    def test_public_release_deterministic_and_restricted_data_excluded(self):
        restricted = self.source / 'skills/consultx-engineering/references/corpus'
        restricted.mkdir(parents=True, exist_ok=True)
        (restricted / 'pages.jsonl').write_text('SYNTHETIC PRIVATE MARKER')
        (self.source / 'arbitrary-secret.txt').write_text('NOT ALLOWLISTED')
        (self.source / 'skills/consultx-engineering/scripts/private_export.py').write_text('UNREVIEWED MODULE')
        (self.source / 'skills/consultx-engineering/scripts/search-private.sqlite3').write_bytes(b'SQLite synthetic')
        archive = build_public(self.source, self.work / 'public.zip')
        before = hashlib.sha256(archive.read_bytes()).hexdigest()
        build_public(self.source, archive)
        self.assertEqual(before, hashlib.sha256(archive.read_bytes()).hexdigest())
        self.assertGreater(validate_archive(archive)['files'], 10)
        with ZipFile(archive) as z:
            self.assertFalse(any('corpus' in n or n.endswith('.sqlite3') or 'arbitrary-secret' in n or 'private_export.py' in n for n in z.namelist()))
            self.assertFalse(any('validation.json' in n for n in z.namelist()))
            self.assertFalse(any(b'SYNTHETIC PRIVATE MARKER' in z.read(n) for n in z.namelist()))

    def test_private_build_refuses_missing_23_source_library(self):
        with self.assertRaisesRegex(ValueError, 'PRIVATE_KNOWLEDGE_UNAVAILABLE'):
            build_private(self.work / 'missing-sources', self.work / 'missing-corpus', self.work / 'edition-private.zip', self.source)

    def test_archive_hash_tampering_rejected(self):
        archive = build_public(self.source, self.work / 'public.zip')
        with ZipFile(archive) as z:
            data = {n: z.read(n) for n in z.namelist()}
        data['consultx-engineering/README.ar.md'] += b'changed'
        with ZipFile(archive, 'w') as z:
            for name, value in data.items():
                z.writestr(name, value)
        with self.assertRaisesRegex(ValueError, 'hash/inventory'):
            validate_archive(archive)

    def test_archive_traversal_rejected(self):
        archive = build_public(self.source, self.work / 'public.zip')
        with ZipFile(archive, 'a') as z:
            z.writestr('consultx-engineering/../../escape.py', b'')
        with self.assertRaisesRegex(ValueError, 'Unsafe ZIP path'):
            validate_archive(archive)

    def test_symlink_rejected_before_packaging(self):
        (self.source / 'linked-private').symlink_to('/etc/passwd')
        with self.assertRaisesRegex(ValueError, 'Symlink'):
            build_public(self.source, self.work / 'public.zip')

    def test_manifest_identity_and_oversize_prompt_rejected(self):
        path = self.source / 'plugin.json'
        original = json.loads(path.read_text())
        changed = json.loads(path.read_text())
        changed['name'] = 'renamed-plugin'
        path.write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, 'identifier'):
            validate_plugin(self.source)
        original['extensions']['com.openai']['interface']['defaultPrompt'][0] = 'x' * 129
        path.write_text(json.dumps(original))
        with self.assertRaisesRegex(ValueError, 'Prompt too long'):
            validate_plugin(self.source)

    def test_secret_pattern_blocks_public_text(self):
        path = self.source / 'skills/consultx-engineering/scripts/engineering.py'
        path.write_text('# Synthetic token: ghp_' + 'A' * 36)
        with self.assertRaisesRegex(ValueError, 'Credential pattern'):
            build_public(self.source, self.work / 'public.zip')

    def test_workflows_have_pr_tests_version_gate_and_public_only_uploads(self):
        folder = ROOT.parent / '.github/workflows'
        validation = yaml.load((folder / 'consultx-independent.yml').read_text(), Loader=yaml.BaseLoader)
        release = yaml.load((folder / 'consultx-release.yml').read_text(), Loader=yaml.BaseLoader)
        self.assertIn('pull_request', validation['on'])
        self.assertIn('push', release['on'])
        for workflow in [validation, release]:
            self.assertEqual(workflow['permissions']['contents'], 'read')
            for job in workflow['jobs'].values():
                for step in job['steps']:
                    if 'uses' in step:
                        self.assertRegex(step['uses'], r'@[a-f0-9]{40}$')
                    if step.get('uses', '').startswith('actions/upload-artifact@'):
                        paths = step['with']['path']
                        self.assertIn('-public.zip', paths)
                        self.assertNotIn('private', paths)
        self.assertIn('--tag', json.dumps(release))

if __name__ == '__main__':
    unittest.main()
