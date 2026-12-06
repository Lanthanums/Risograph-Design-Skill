"""Artifact-local output/sidecars and spec-relative source paths."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
import io
import os
import uuid


PICTURE_SUFFIXES = ('.png', '.jpg', '.jpeg', '.webp')


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def atomic_json(path, payload, **options):
    """Publish a complete private JSON document in the destination directory."""
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    # CPython tempfile retries PermissionError on Windows directories. A UUID
    # with exclusive creation gives one bounded attempt, including sandbox denial.
    staging=path.parent / ('riso-'+uuid.uuid4().hex+'.json')
    fd=os.open(staging,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as fh:
            json.dump(payload, fh, **options)
        os.replace(staging,path)
    finally:
        if os.path.exists(staging):os.remove(staging)


def resolve_input(raw, base_dir=None):
    path = Path(raw).expanduser()
    return (Path(base_dir or Path.cwd()) / path).resolve()


def input_path(raw, base_dir=None, role='asset', directory=False):
    path = resolve_input(raw, base_dir)
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError(f'Missing input {role}: {path}')
    return path


def paths(artifact):
    out = Path(artifact).resolve()
    return out, out.with_suffix('.style.json'), out.parent / (out.stem+'-media')


def read_style(artifact):
    _, sidecar, _ = paths(artifact)
    if not sidecar.exists():
        sidecar = sidecar.parent / 'style.json'
    return json.loads(sidecar.read_text(encoding='utf-8')) if sidecar.exists() else {}


def discover_media(artifact):
    out, _, media = paths(artifact)
    return media if media.is_dir() else out.parent / 'media'


def background_manifest(media, *, declared_only=False):
    """An embedded-file index provides lookup, without asserting a print design."""
    if not media:
        return None
    path = Path(media) / "manifest.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if declared_only and data.get("kind") == "embedded-plates":
        return None
    return data


def background_file(media, page):
    """Use the exact embedded print plate named by the artifact manifest."""
    directory = Path(media)
    manifest = background_manifest(directory)
    if manifest is not None:
        for entry in manifest.get('pages', []):
            name = entry.get('file', '')
            if entry.get('page') == page and name and Path(name).name == name:
                candidate = directory / name
                if candidate.is_file():
                    return candidate
    for ext in ('.jpg', '.png', '.jpeg'):
        candidate = directory / f'bg{page}{ext}'
        if candidate.is_file():
            return candidate
    return None


def write_style(artifact, style):
    out, sidecar, _ = paths(artifact)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(style, ensure_ascii=False, indent=2)
    sidecar.write_text(payload, encoding='utf-8')
    alias = out.parent / 'style.json'
    if not alias.exists():
        alias.write_text(payload, encoding='utf-8')
    return str(sidecar)


def legacy_media_alias(artifact):
    out, _, media = paths(artifact)
    alias = out.parent / 'media'
    if not alias.exists() and media.is_dir():
        shutil.copytree(media, alias)


def canonical_pptx(path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as target:
        for name in sorted(source.namelist()):
            entry = zipfile.ZipInfo(name, (1980,1,1,0,0,0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(entry, source.read(name))
    Path(path).write_bytes(buffer.getvalue())


def save_pptx(prs,path):
    """Canonicalize staging, then atomically replace the editable artifact."""
    path=Path(path).resolve()
    path.parent.mkdir(parents=True,exist_ok=True)
    staging=path.with_name('.'+path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        prs.save(staging)
        canonical_pptx(staging)
        os.replace(staging,path)
    except PermissionError as exc:
        raise ValueError(f'Cannot publish {path}; close the file in PowerPoint or choose a writable output path') from exc
    finally:
        if staging.exists():staging.unlink()
