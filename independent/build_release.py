"""Reproducible public plugin archives. Restricted knowledge is never a release asset."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
PLUGIN = ROOT / 'consultx-plugin'
SKILL = 'skills/consultx-engineering/'
# Positive list: adding a file to the repository does not silently publish it.
TOP_FILES = {'plugin.json', '.codex-plugin/plugin.json', 'README.md', 'README.ar.md', 'CHANGELOG.md', 'VALIDATION.md', 'assets/icon.png', 'assets/vendor/three.bundle.js', 'assets/vendor/THREE-LICENSE.txt'}
REFERENCES = {'authority-policy.md', 'engineering-handbook.md', 'knowledge-guide.md', 'source-audit.json', 'tool-guide.md', 'cloud-runtime.md'}
SCRIPTS = {'build_reference_index.py', 'engineering.py', 'import_nfpa.py', 'import_pdfs.py', 'integrations.py', 'knowledge.py', 'layout.py', 'reference_router.py', 'supporting_library.py'}
TESTS = {'test_engineering.py', 'test_integrations.py', 'test_knowledge.py', 'test_knowledge_integrity.py', 'test_reference_router.py', 'test_source_integrity.py', 'test_supporting_library.py', 'test_threejs.cjs'}
FORBIDDEN_PARTS = {'corpus', 'private_sources', 'private', 'knowledge', 'node_modules', '__pycache__', '.git'}
FORBIDDEN_SUFFIXES = {'.pdf', '.sqlite', '.sqlite3', '.db', '.jsonl', '.pyc', '.pem', '.key'}

def public_file(path: Path) -> bool:
    rel = path.as_posix()
    if any(p.lower() in FORBIDDEN_PARTS or p.startswith('.env') for p in path.parts):
        return False
    if path.suffix.lower() in FORBIDDEN_SUFFIXES:
        return False
    if rel in TOP_FILES:
        return True
    if rel == SKILL + 'SKILL.md':
        return True
    if rel.startswith(SKILL + 'references/'):
        return path.name in REFERENCES and len(path.parts) == 4
    if rel.startswith(SKILL + 'scripts/'):
        return len(path.parts) == 4 and path.name in SCRIPTS
    if rel.startswith(SKILL + 'tests/'):
        return len(path.parts) == 4 and path.name in TESTS
    if rel in {SKILL + 'assets/examples/layout-input.json', SKILL + 'assets/examples/hydraulic-input.json', SKILL + 'examples/concept-layout.json', SKILL + 'examples/hydraulic-network.json'}:
        return True
    return False

def _add(z: ZipFile, name: str, data: bytes) -> None:
    info = ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    z.writestr(info, data)

def build_public(source: Path = PLUGIN, output: Path | None = None) -> Path:
    from validate_plugin import validate_plugin
    validate_plugin(source)
    version = json.loads((source / 'plugin.json').read_text())['version']
    output = output or ROOT / f'consultx-engineering-v{version}-public.zip'
    if output.resolve().is_relative_to(source.resolve()):
        raise ValueError('Archive must be outside the plugin directory')
    members = {}
    for f in sorted(source.rglob('*')):
        rel = f.relative_to(source)
        if f.is_symlink():
            raise ValueError(f'Symlink in package: {rel}')
        if f.is_file() and public_file(rel):
            members[rel.as_posix()] = f.read_bytes()
    manifest = {'edition': 'PUBLIC', 'plugin': 'consultx-engineering', 'version': version,
                'restricted_knowledge_included': False,
                'files': {name: hashlib.sha256(data).hexdigest() for name, data in members.items()}}
    members['PACKAGE-MANIFEST.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'w') as z:
        for name, data in sorted(members.items()):
            _add(z, 'consultx-engineering/' + name, data)
    from validate_plugin import validate_archive
    validate_archive(output)
    output.with_suffix(output.suffix + '.sha256').write_text(hashlib.sha256(output.read_bytes()).hexdigest() + '  ' + output.name + '\n')
    return output

def build_private(sources: Path, corpus: Path, output: Path, source: Path = PLUGIN) -> Path:
    """Create a local-only edition after all declared PDFs and page texts reverify.

    Deliberately has no CI upload or public release path. Redistribution rights
    are not implied by private access. The caller controls authorized storage.
    """
    import sys
    sys.path.insert(0, str(source / 'skills/consultx-engineering/scripts'))
    from import_pdfs import audit_sources
    register = source / 'skills/consultx-engineering/references/source-audit.json'
    report = audit_sources(register, sources, corpus)
    if report['status'] != 'PASS' or report['declared_sources'] != 23 or report['validated_sources'] != 23:
        raise ValueError('PRIVATE_KNOWLEDGE_UNAVAILABLE: all 23 source documents and corpus page texts must pass integrity verification')
    if output.resolve().is_relative_to(ROOT.parent.resolve()) or not output.name.endswith('-private.zip'):
        raise ValueError('Private archive must be outside the public repository and end in -private.zip')
    for directory in [sources, corpus]:
        if not directory.is_dir() or any(p.is_symlink() for p in directory.rglob('*')):
            raise ValueError('Private inputs must be regular directories without symlinks')
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        public = build_public(source, Path(tmp) / 'public.zip')
        with ZipFile(public) as z:
            members = {n: z.read(n) for n in z.namelist() if not n.endswith('PACKAGE-MANIFEST.json')}
        prefix = 'consultx-engineering/skills/consultx-engineering/references/'
        declarations = json.loads(register.read_text())
        for group in ['pdfs', 'nfpa_sources', 'supporting_sources']:
            for item in declarations.get(group, []):
                members[prefix + 'private_sources/' + item['file']] = (sources / item['file']).read_bytes()
        for group in ['pdfs', 'nfpa_sources', 'supporting_sources']:
            for item in declarations.get(group, []):
                year = str(item['edition'])
                code = item.get('code')
                base = ('EDU' if code == 'EDU' else 'SBC' + code) if code else None
                candidates = ([corpus / item['corpus_file']] if item.get('corpus_file') else
                              [corpus / f'{base}-{year}.jsonl', corpus / f'{base}.jsonl'] if base else
                              [corpus / f"NFPA{item['standard']}-{year}.jsonl"] if item.get('standard') else
                              [corpus / f"{item.get('source_id')}-{year}.jsonl"])
                f = next(p for p in candidates if p.is_file())
                members[prefix + 'corpus/' + f.relative_to(corpus).as_posix()] = f.read_bytes()
        members['consultx-engineering/PRIVATE-INTEGRITY.json'] = (json.dumps(report, indent=2) + '\n').encode()
        inventory = {'edition': 'PRIVATE', 'restricted_knowledge_included': True,
                     'files': {n: hashlib.sha256(data).hexdigest() for n, data in members.items()}}
        members['consultx-engineering/PACKAGE-MANIFEST.json'] = (json.dumps(inventory, indent=2, sort_keys=True) + '\n').encode()
        output.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output, 'w') as z:
            for name, data in sorted(members.items()):
                _add(z, name, data)
        with ZipFile(output) as z:
            if z.testzip() is not None:
                raise ValueError('Private archive CRC failure')
        output.with_suffix(output.suffix + '.sha256').write_text(hashlib.sha256(output.read_bytes()).hexdigest() + '  ' + output.name + '\n')
    return output

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--private-sources', type=Path)
    parser.add_argument('--private-corpus', type=Path)
    args = parser.parse_args()
    if args.private_sources or args.private_corpus:
        if not all([args.private_sources, args.private_corpus, args.output]):
            parser.error('Private build requires --private-sources, --private-corpus and --output outside this repository')
        print(build_private(args.private_sources, args.private_corpus, args.output))
    else:
        print(build_public(output=args.output))

if __name__ == '__main__':
    main()
