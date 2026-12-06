"""Shared, SHA-verified render reuse. QA always runs against the saved artifacts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import uuid


from artifact_io import atomic_json, sha
from font_catalog import catalog_stamp


def cache_key(identity):
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()


def binary_stamps(paths):
    stamps = {}
    for name in paths:
        if name and Path(name).is_file():
            path = Path(name).resolve()
            stat = path.stat()
            stamps[str(path)] = [stat.st_size, stat.st_mtime_ns]
    return stamps


def identity(deck, options, font_rows=None):
    import render
    from run_manifest import renderer_version, presentation_fonts
    parser = argparse.ArgumentParser(add_help=False)
    for name in ('system', 'autodiscover', 'keep-pdf'):
        parser.add_argument('--' + name, action='store_true')
    for name in ('kit', 'node', 'pages'):
        parser.add_argument('--' + name)
    parser.add_argument('--dpi', type=int, default=110)
    args = parser.parse_args(options)
    route = render.pick_route(args)
    binaries = binary_stamps(route[1:] if route else ())
    from importlib.metadata import version, PackageNotFoundError
    try:
        raster = version('PyMuPDF')
    except PackageNotFoundError:
        raster = None
    rows = presentation_fonts(deck) if font_rows is None else font_rows
    return dict(schema=1, pptx_sha256=sha(deck),
                pdf_name=Path(deck).stem if args.keep_pdf else None,
                options=vars(args), route=route, binaries=binaries, profile_path=str(render.profile_path()),
                renderer_version=renderer_version(render.find_soffice()),
                raster_version=raster,
                code={name: sha(Path(__file__).with_name(name)) for name in
                      ('render.py', 'render_cache.py', 'run_manifest.py', 'state_paths.py')},
                font_catalog=catalog_stamp(),
                fonts={f"{row['family']}:{row['bold']}": row.get('sha256') for row in rows})


def verified(folder, key):
    """Corrupt or incomplete optional cache data is a miss, including bad JSON."""
    folder = Path(folder)
    try:
        record = json.loads((folder / '.render-cache.json').read_text(encoding='utf-8'))
        signature = record['identity']
        if cache_key(signature) != key:
            return None
        files = record['files']
        if record['key'] != key or not isinstance(files, dict) or 'render.json' not in files:
            return None
        for name, digest in files.items():
            if not name or Path(name).name != name or not (folder / name).is_file():
                return None
            if sha(folder / name) != digest:
                return None
        metadata = json.loads((folder / 'render.json').read_text(encoding='utf-8'))
        options = signature['options']
        if metadata['source_sha256'] != signature['pptx_sha256'] or metadata['dpi'] != options['dpi']:
            return None
        pages = metadata['pages']
        if not isinstance(pages, list) or len(pages) != len(set(pages)):
            return None
        expected = {'render.json', *pages}
        if options['keep_pdf']:
            expected.add(signature['pdf_name'] + '.pdf')
        if set(files) != expected:
            return None
        if not pages or set(pages) != {n for n in files if n.startswith('page-') and n.endswith('.png')}:
            return None
        if any(metadata['png_hashes'].get(n) != files[n] for n in pages):
            return None
        if {p.name for p in folder.glob('page-*.png')} != set(pages):
            return None
        return record
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def copy_files(source, target, files):
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    for name in files:
        stage = target / ('.' + name + '.' + uuid.uuid4().hex)
        try:
            shutil.copy2(Path(source) / name, stage)
            os.replace(stage, target / name)
        finally:
            stage.unlink(missing_ok=True)
    for stale in target.glob('page-*.png'):
        if stale.name not in files:
            stale.unlink()


def render_cached(deck, preview, options, execute, mode='fast', font_rows=None):
    """Cache only renderer outputs; audit forces actual conversion and fresh QA."""
    from state_paths import state_path
    signature = identity(deck, options, font_rows)
    key = cache_key(signature)
    preview = Path(preview)
    directory = state_path('render-cache-v4') / key
    if mode != 'audit':
        if verified(preview, key):
            return 'CACHE_HIT'
        record = verified(directory, key)
        if record:
            copy_files(directory, preview, record['files'])
            atomic_json(preview / '.render-cache.json', record, sort_keys=True)
            return 'CACHE_HIT'
    execute()
    remember(deck, preview, options, signature=signature)
    return 'RENDERED_ONCE'


def remember(deck, preview, options, signature=None):
    """Bind an already completed renderer/batch result to the shared cache."""
    from state_paths import state_path
    preview = Path(preview)
    signature = identity(deck, options) if signature is None else signature
    key = cache_key(signature)
    directory = state_path('render-cache-v4') / key
    metadata = json.loads((preview / 'render.json').read_text(encoding='utf-8'))
    if metadata['source_sha256'] != signature['pptx_sha256'] or metadata['dpi'] != signature['options']['dpi']:
        raise ValueError('Renderer metadata does not match the saved PPTX and DPI')
    names = ['render.json', *metadata['pages']]
    if signature['options']['keep_pdf']:
        names.append(Path(deck).stem + '.pdf')
    if any(Path(name).name != name for name in names):
        raise ValueError('Renderer output names must be local files')
    record = dict(key=key, identity=signature, files={name: sha(preview / name) for name in names})
    atomic_json(preview / '.render-cache.json', record, sort_keys=True)
    # Cache storage is optional; an unwritable cache must not invalidate a render.
    try:
        copy_files(preview, directory, record['files'])
        atomic_json(directory / '.render-cache.json', record, sort_keys=True)
    except OSError:
        pass
    return record
