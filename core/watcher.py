from os import fsdecode
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from .scanner import excluded, exclusions


class DirectoryWatcher(FileSystemEventHandler):
    def __init__(self, root, rules, notify):
        self.root = root
        self.spec = exclusions(rules)
        self.notify = notify
        self.observer = Observer()

    def start(self):
        self.observer.schedule(self, str(self.root), recursive=True)
        self.observer.start()

    def close(self):
        self.observer.stop()
        if self.observer.ident is not None:
            self.observer.join()
        else:
            self.observer.unschedule_all()

    def on_any_event(self, event):
        if event.event_type not in ('created', 'deleted', 'modified', 'moved'):
            return
        # Watchdog reports parent directory metadata changes for file events,
        # including changes to excluded files. Only dispatch structural dir events.
        if event.is_directory and event.event_type == 'modified':
            return
        for name in (event.src_path, event.dest_path):
            if not name:
                continue
            path = Path(fsdecode(name))
            if not path.is_relative_to(self.root):
                continue
            rel = path.relative_to(self.root).as_posix()
            if rel != '.' and not excluded(self.spec, rel + ('/' if event.is_directory else '')):
                self.notify()
                return
