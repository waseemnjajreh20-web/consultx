"""Validate portable/Codex identity, marketplace paths, skill syntax and release integrity.

Local validation is not OpenAI directory acceptance or a ChatGPT invocation test.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import yaml

ROOT = Path(__file__).resolve().parent
SCHEMA_URL = 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json'
CATEGORIES = {'Business & Operations', 'Communication', 'Creativity', 'Data & Analytics', 'Developer Tools', 'Education & Research', 'Entertainment', 'Finance', 'Healthcare', 'Other', 'Productivity', 'Scientific Research', 'Security', 'Travel'}
SEMVER = re.compile(r'^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$')
SECRET = re.compile(r'(?:gh[pousr]_[A-Za-z0-9]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|sk-[A-Za-z0-9]{40,})')

def require(condition, message):
    if not condition:
        raise ValueError(message)

def read_json(path):
    return json.loads(path.read_text(encoding='utf8'))

def validate_plugin(source: Path, official_schema: Path | None = None) -> dict:
    source = source.resolve()
    manifest = read_json(source / 'plugin.json')
    require(manifest.get('$schema') == SCHEMA_URL, 'Portable schema declaration missing')
    require(manifest.get('name') == 'consultx-engineering', 'Plugin identifier changed')
    require(isinstance(manifest.get('version'), str) and SEMVER.fullmatch(manifest['version']), 'Invalid version')
    require(isinstance(manifest.get('author'), dict) and bool(manifest['author'].get('name')), 'Author missing')
    require(bool(manifest.get('description')), 'Description missing')
    require(not ({'skills', 'apps', 'interface', 'mcpServers'} & manifest.keys()), 'Nonportable root fields')
    settings = manifest['extensions']['com.openai']
    require(not settings.get('apps'), 'Public upload cannot declare an app binding')
    interface = settings['interface']
    require(interface.get('category') in CATEGORIES, 'Unknown OpenAI category')
    for field, limit in [('displayName', 30), ('shortDescription', 30), ('longDescription', 4000), ('developerName', 80)]:
        value = interface.get(field)
        require(isinstance(value, str) and 0 < len(value.strip()) <= limit, f'Invalid {field}')
    require(isinstance(interface.get('capabilities'), list) and all(isinstance(x, str) and x.strip() for x in interface['capabilities']), 'Invalid capabilities')
    prompts = interface.get('defaultPrompt', [])
    prompts = [prompts] if isinstance(prompts, str) else prompts
    require(isinstance(prompts, list) and 0 < len(prompts) <= 3, 'Invalid default prompts')
    require(all(isinstance(p, str) and 0 < len(p) <= 128 and '\n' not in p for p in prompts), 'Prompt too long or malformed')
    require(len(set(' '.join(p.split()) for p in prompts)) == len(prompts), 'Duplicate prompts')
    for key in ['logo', 'composerIcon']:
        rel = Path(interface[key])
        require(not rel.is_absolute() and (source / rel).resolve().is_relative_to(source), 'Escaping icon path')
        require((source / rel).is_file() and (source / rel).stat().st_size <= 5 * 1024 * 1024, 'Missing/oversize icon')
    compatibility = read_json(source / '.codex-plugin/plugin.json')
    for field in ['name', 'version', 'description', 'author']:
        require(compatibility.get(field) == manifest.get(field), f'Compatibility mismatch: {field}')
    require(compatibility.get('interface') == interface, 'Compatibility interface mismatch')
    require(not compatibility.get('apps'), 'Compatibility app binding excluded from public upload')
    require(not (source / '.app.json').exists(), 'App file excluded from public upload')
    skills = list((source / 'skills').glob('*/SKILL.md'))
    require(bool(skills), 'No usable skill')
    names = []
    for f in skills:
        text = f.read_text(encoding='utf8')
        require(len(text.encode()) <= 1024 * 1024 and text.startswith('---\n'), 'Invalid skill file')
        pieces = text.split('---', 2)
        require(len(pieces) == 3, 'Unclosed YAML frontmatter')
        metadata = yaml.safe_load(pieces[1])
        require(isinstance(metadata, dict), 'Skill metadata must be an object')
        require(all(isinstance(metadata.get(k), str) and metadata[k].strip() for k in ['name', 'description']), 'Invalid skill metadata')
        require(metadata['name'] == f.parent.name, 'Skill name differs from directory')
        names.append(metadata['name'])
        require('ENGINEER_REVIEW_REQUIRED' in text, 'Review status missing')
    require(len(names) == len(set(names)), 'Duplicate skill names')
    from build_release import public_file
    for f in source.rglob('*'):
        require(not f.is_symlink(), 'Symlink in plugin')
        if f.is_file() and public_file(f.relative_to(source)) and f.suffix in {'.py', '.json', '.md', '.yaml', '.yml'}:
            require(not SECRET.search(f.read_text(encoding='utf8')), f'Credential pattern in {f.name}')
    if official_schema:
        import jsonschema
        jsonschema.Draft202012Validator(read_json(official_schema)).validate(manifest)
    return {'plugin': manifest['name'], 'version': manifest['version'], 'skills': names,
            'official_schema_validated': official_schema is not None}

def validate_marketplace(repo: Path) -> dict:
    marketplace = read_json(repo / '.agents/plugins/marketplace.json')
    require(marketplace.get('name') == 'consultx-engineering', 'Marketplace identity changed')
    require(bool(marketplace.get('interface', {}).get('displayName')), 'Marketplace display name missing')
    entries = marketplace['plugins']
    require(len(entries) == 1, 'Expected one independent plugin')
    for entry in entries:
        require(entry.get('name') == 'consultx-engineering', 'Marketplace plugin identity changed')
        rel = entry['source']['path']
        require(entry['source']['source'] == 'local' and rel.startswith('./'), 'Unsupported marketplace source')
        dest = (repo / rel).resolve()
        require(dest.is_relative_to(repo.resolve()), 'Marketplace path escapes repository')
        require(entry.get('category') in CATEGORIES, 'Invalid marketplace category')
        require(entry.get('policy') == {'installation': 'AVAILABLE', 'authentication': 'ON_INSTALL'}, 'Invalid marketplace policy')
        validate_plugin(dest)
    return {'marketplace': marketplace['name'], 'plugins': len(entries)}

def validate_archive(archive: Path) -> dict:
    from build_release import public_file
    with ZipFile(archive) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), 'Duplicate ZIP member')
        require(bool(names) and sum(i.file_size for i in z.infolist()) <= 100 * 1024 * 1024, 'Archive empty/too large')
        require(all(i.file_size <= 10 * 1024 * 1024 for i in z.infolist()), 'Archive member too large')
        for info in z.infolist():
            rel = PurePosixPath(info.filename)
            require(rel.as_posix() == info.filename and not info.filename.endswith('/'), 'Noncanonical ZIP path')
            require(not rel.is_absolute() and '..' not in rel.parts and '\\' not in info.filename, 'Unsafe ZIP path')
            require(rel.parts[0] == 'consultx-engineering' and len(rel.parts) > 1, 'Ambiguous plugin root')
            require((info.external_attr >> 16) & 0o170000 != 0o120000, 'ZIP symlink excluded')
            member = Path(*rel.parts[1:])
            require(str(member) == 'PACKAGE-MANIFEST.json' or public_file(member), f'Forbidden public member: {member}')
        require(z.testzip() is None, 'ZIP CRC failure')
        prefix = 'consultx-engineering/'
        inventory = json.loads(z.read(prefix + 'PACKAGE-MANIFEST.json'))
        require(inventory.get('edition') == 'PUBLIC' and inventory.get('restricted_knowledge_included') is False, 'Wrong release edition')
        hashes = {name[len(prefix):]: hashlib.sha256(z.read(name)).hexdigest() for name in names if name != prefix + 'PACKAGE-MANIFEST.json'}
        require(inventory.get('files') == hashes, 'Archive hash/inventory mismatch')
        with tempfile.TemporaryDirectory() as tmp:
            z.extractall(tmp)
            result = validate_plugin(Path(tmp) / 'consultx-engineering')
        require(inventory.get('version') == result['version'], 'Archive version mismatch')
        return {**result, 'files': len(names), 'sha256': hashlib.sha256(archive.read_bytes()).hexdigest()}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plugin', type=Path, default=ROOT / 'consultx-plugin')
    p.add_argument('--schema', type=Path)
    p.add_argument('--marketplace', action='store_true')
    p.add_argument('--archive', type=Path)
    p.add_argument('--tag')
    args = p.parse_args()
    result = validate_plugin(args.plugin, args.schema)
    if args.tag:
        require(args.tag == 'v' + result['version'], 'Tag differs from plugin version')
    if args.marketplace:
        result['marketplace'] = validate_marketplace(ROOT.parent)
    if args.archive:
        result['archive'] = validate_archive(args.archive)
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
