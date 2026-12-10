from pathlib import Path

from PyInstaller.utils.hooks.qt import add_qt6_dependencies, pyside6_library_info

# Limit QML before dependency resolution: Python excludes cannot prevent a
# QML plugin from pulling in its native Qt libraries (notably WebEngine).
quick_modules = {'Controls', 'Dialogs', 'Effects', 'Layouts', 'Shapes', 'Templates', 'Window'}


def keep(entry):
    _, destination = entry
    parts = Path(destination).parts
    module = parts[parts.index('qml') + 1:]
    return (not module or module[0] in ('QtQml', 'Qt5Compat')
            or (module[0] == 'QtQuick' and (len(module) == 1 or module[1] in quick_modules))
            or module[:3] == ('Qt', 'labs', 'folderlistmodel'))


hiddenimports, binaries, datas = add_qt6_dependencies(__file__)
qml_binaries, qml_datas = pyside6_library_info.collect_qtqml_files()
binaries += [entry for entry in qml_binaries if keep(entry)]
datas += [entry for entry in qml_datas if keep(entry)]
