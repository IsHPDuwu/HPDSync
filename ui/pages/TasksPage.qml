import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import RinUI 1.0 as R

ColumnLayout {
    id: page
    required property QtObject bridge
    property string status: "Ready"
    property real progress: 0
    function endpointName(endpointId) {
        const endpoint = bridge.endpoints.find(item => item.id === endpointId)
        return endpoint ? endpoint.name : "Missing endpoint"
    }

    Connections {
        target: page.bridge
        function onProgressChanged(done, total) {
            page.progress = total ? done / total : 1
            page.status = done + " / " + total + " files"
        }
        function onCompleted(ok, message) { page.status = (ok ? "Finished: " : "Attention: ") + message }
    }
    RowLayout {
        Layout.fillWidth: true
        R.Text { text: "Backup tasks"; font.pixelSize: 22; Layout.fillWidth: true }
        R.Button { text: "New task"; enabled: !page.bridge.busy && page.bridge.endpoints.length > 0; onClicked: editor.edit(null) }
    }
    ListView {
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: 8
        clip: true
        model: page.bridge.tasks
        C.ScrollBar.vertical: C.ScrollBar {}
        delegate: RowLayout {
            required property var modelData
            width: ListView.view.width - 12
            ColumnLayout {
                Layout.fillWidth: true
                R.Text { text: modelData.name; font.bold: true; Layout.fillWidth: true; elide: Text.ElideRight }
                R.Text {
                    text: modelData.source + "  >  " + page.endpointName(modelData.endpoint_id)
                          + (modelData.subdirectory ? " / " + modelData.subdirectory : "")
                    Layout.fillWidth: true; elide: Text.ElideMiddle; opacity: 0.7
                }
            }
            R.Button { text: "Run"; enabled: !page.bridge.busy; onClicked: page.bridge.runTask(modelData.id) }
            R.Button { text: "Edit"; enabled: !page.bridge.busy; onClicked: editor.edit(modelData) }
        }
    }
    R.ProgressBar { Layout.fillWidth: true; from: 0; to: 1; value: page.progress }
    R.Text { text: page.status; Layout.fillWidth: true; wrapMode: Text.Wrap }

    C.Dialog {
        id: editor
        title: taskId ? "Edit task" : "New task"
        anchors.centerIn: C.Overlay.overlay
        width: Math.min(500, page.width)
        modal: true
        property string taskId: ""
        property string error: ""
        function edit(task) {
            taskId = task ? task.id : ""
            taskName.text = task ? task.name : ""
            source.text = task ? task.source : ""
            subdirectory.text = task ? task.subdirectory : ""
            endpointPicker.currentIndex = task ? endpointPicker.indexOfValue(task.endpoint_id) : 0
            policy.currentIndex = task ? policy.find(task.delete_policy) : 0
            interval.value = task ? task.interval_minutes : 0
            exclusions.text = task ? task.exclusions.join("\n") : ""
            strict.checked = task ? task.strict_hash : false
            verify.checked = task ? task.verify_remote : false
            watch.checked = task ? task.watch_enabled : false
            error = ""
            open()
        }
        contentItem: ColumnLayout {
            C.TextField { id: taskName; Layout.fillWidth: true; placeholderText: "Task name" }
            C.TextField { id: source; Layout.fillWidth: true; placeholderText: "Source directory (read-only)" }
            C.ComboBox {
                id: endpointPicker
                Layout.fillWidth: true
                model: page.bridge.endpoints
                textRole: "name"
                valueRole: "id"
            }
            C.TextField {
                id: subdirectory; Layout.fillWidth: true
                placeholderText: "Relative subdirectory (blank for local endpoint root)"
            }
            RowLayout {
                C.Label { text: "Deletion" }
                C.ComboBox { id: policy; model: ["keep", "trash", "mirror"] }
                C.Label { text: "Interval (min, 0 = manual)" }
                C.SpinBox { id: interval; from: 0; to: 10080; editable: true }
            }
            C.TextArea { id: exclusions; Layout.fillWidth: true; placeholderText: "Exclusions (one pattern per line)" }
            RowLayout {
                C.CheckBox { id: strict; text: "Strict hash" }
                C.CheckBox { id: verify; text: "Verify target" }
            }
            C.CheckBox { id: watch; text: "实时监听文件变化（自动增量备份）" }
            C.Label { Layout.fillWidth: true; text: editor.error; visible: text.length > 0; wrapMode: Text.Wrap }
            RowLayout {
                C.Button { text: "Remove task"; visible: editor.taskId !== ""; onClicked: removeConfirm.open() }
                Item { Layout.fillWidth: true }
                C.Button { text: "Cancel"; onClicked: editor.close() }
                C.Button {
                    text: "Save"
                    onClicked: {
                        editor.error = page.bridge.saveTask({
                            id: editor.taskId, name: taskName.text.trim(), source: source.text.trim(),
                            endpoint_id: endpointPicker.currentValue, subdirectory: subdirectory.text.trim(), delete_policy: policy.currentText,
                            interval_minutes: interval.value, exclusions: exclusions.text.split("\n").filter(s => s.length),
                            strict_hash: strict.checked, verify_remote: verify.checked, watch_enabled: watch.checked
                        })
                        if (!editor.error) editor.close()
                    }
                }
            }
        }
    }
    C.Dialog {
        id: removeConfirm
        title: "Remove task configuration?"
        modal: true
        anchors.centerIn: C.Overlay.overlay
        standardButtons: C.Dialog.Yes | C.Dialog.No
        C.Label { text: "Existing backup files will be kept." }
        onAccepted: {
            editor.error = page.bridge.removeTask(editor.taskId)
            if (!editor.error) editor.close()
        }
    }
}
