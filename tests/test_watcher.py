from watchdog.events import DirModifiedEvent, FileCreatedEvent, FileMovedEvent, FileOpenedEvent

from core.watcher import DirectoryWatcher


def test_filters_events_and_checks_both_move_paths(workspace):
    notifications = []
    watcher = DirectoryWatcher(workspace, ['ignored/', '*.skip'], lambda: notifications.append(True))
    visible = str(workspace / 'visible.txt')
    ignored = str(workspace / 'ignored' / 'visible.txt')
    temporary = str(workspace / 'draft.tmp')
    for event in (DirModifiedEvent(str(workspace)), FileOpenedEvent(visible), FileCreatedEvent(ignored),
                  FileMovedEvent(temporary, ignored), FileCreatedEvent(str(workspace.parent / 'outside'))):
        watcher.on_any_event(event)
    assert notifications == []
    for event in (FileCreatedEvent(visible), FileMovedEvent(temporary, visible), FileMovedEvent(visible, ignored)):
        watcher.on_any_event(event)
    assert notifications == [True, True, True]
