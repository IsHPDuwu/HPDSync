from pathlib import Path

from loguru import logger
from pathspec import PathSpec

DEFAULTS = ('~$*', '*.tmp', '*.crdownload', '*.part', 'Thumbs.db',
            'desktop.ini', '.DS_Store', '__pycache__/', 'node_modules/', '.git/', '*.swp')


def exclusions(rules):
    return PathSpec.from_lines('gitwildmatch', [*DEFAULTS, *rules])


def excluded(spec, rel):
    path = Path(rel)
    return spec.match_file(rel) or any(
        spec.match_file(parent.as_posix() + '/') for parent in path.parents if parent != Path('.')
    )


def scan(root, spec):
    files = {}
    uncertain = set()

    def on_error(exc):
        uncertain.add(Path(exc.filename).relative_to(root).as_posix())
        logger.warning('Cannot scan source: {}', exc)

    for directory, dirs, names in root.walk(on_error=on_error, follow_symlinks=False):
        for name in dirs[:]:
            path = directory / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink() or path.is_junction() or spec.match_file(rel + '/'):
                dirs.remove(name)
                uncertain.add(rel)
        for name in names:
            path = directory / name
            rel = path.relative_to(root).as_posix()
            if spec.match_file(rel):
                continue
            try:
                if not path.is_symlink() and path.is_file():
                    files[rel] = path.stat()
                else:
                    uncertain.add(rel)
            except OSError as exc:
                uncertain.add(rel)
                logger.warning('Cannot stat source {}: {}', rel, exc)
    return files, uncertain
