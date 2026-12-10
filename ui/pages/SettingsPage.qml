import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import RinUI 1.0 as R

C.ScrollView {
    id: page
    required property QtObject bridge
    contentWidth: availableWidth
    clip: true

    ColumnLayout {
        width: page.availableWidth
        spacing: 10
        R.Text { text: "Storage endpoints"; font.pixelSize: 22 }
        R.Text {
            Layout.fillWidth: true
            text: "Save a storage root once, then choose it and a subdirectory when editing any task."
            wrapMode: Text.Wrap
        }
        RowLayout {
            Layout.fillWidth: true
            C.ComboBox {
                id: endpointPicker
                Layout.fillWidth: true
                model: page.bridge.endpoints
                textRole: "name"
            }
            R.Button {
                text: "Edit"
                enabled: endpointPicker.currentIndex >= 0 && !page.bridge.busy
                onClicked: endpointEditor.edit(page.bridge.endpoints[endpointPicker.currentIndex])
            }
            R.Button { text: "Add endpoint"; enabled: !page.bridge.busy; onClicked: endpointEditor.edit(null) }
        }
        C.Label {
            Layout.fillWidth: true
            wrapMode: Text.WrapAnywhere
            text: {
                const e = page.bridge.endpoints[endpointPicker.currentIndex]
                if (!e) return "No storage endpoints configured."
                return e.backend === "local" ? "Local | " + e.root : "WebDAV | " + (e.webdav_url || "Not configured")
            }
        }
        R.Text { text: "Backup safety"; font.pixelSize: 19; Layout.topMargin: 16 }
        C.CheckBox {
            id: mirror
            text: "Allow permanent deletion for mirror tasks"
            checked: page.bridge.settings.allow_mirror_delete
        }
        C.CheckBox {
            id: fallback
            text: "Allow non-atomic WebDAV replacement (may lose the previous backup)"
            checked: page.bridge.settings.allow_non_atomic_webdav_replace
        }
        R.Button {
            text: "Save settings"
            enabled: !page.bridge.busy
            onClicked: status.text = page.bridge.saveSettings({
                allow_mirror_delete: mirror.checked,
                allow_non_atomic_webdav_replace: fallback.checked,
                concurrency: page.bridge.settings.concurrency
            }) || "Settings saved"
        }
        R.Text { id: status; Layout.fillWidth: true; wrapMode: Text.Wrap }
    }

    C.Dialog {
        id: endpointEditor
        title: endpointId ? "Edit storage endpoint" : "Add storage endpoint"
        anchors.centerIn: C.Overlay.overlay
        width: Math.min(510, page.width)
        modal: true
        property string endpointId: ""
        property string error: ""
        property bool hasPassword: false

        function edit(endpoint) {
            endpointId = endpoint ? endpoint.id : ""
            endpointName.text = endpoint ? endpoint.name : ""
            kind.currentIndex = endpoint && endpoint.backend === "webdav" ? 1 : 0
            localRoot.text = endpoint && endpoint.root ? endpoint.root : ""
            url.text = endpoint && endpoint.webdav_url ? endpoint.webdav_url : ""
            user.text = endpoint && endpoint.webdav_user ? endpoint.webdav_user : ""
            password.clear()
            hasPassword = endpoint ? !!endpoint.has_password : false
            error = ""
            open()
        }
        onClosed: password.clear()
        contentItem: ColumnLayout {
            C.TextField { id: endpointName; Layout.fillWidth: true; placeholderText: "Endpoint name" }
            C.ComboBox { id: kind; Layout.fillWidth: true; model: ["Local", "WebDAV"]; enabled: !endpointEditor.endpointId }
            C.TextField {
                id: localRoot; Layout.fillWidth: true; placeholderText: "Absolute local storage root"
                visible: kind.currentIndex === 0
            }
            C.TextField {
                id: url; Layout.fillWidth: true; placeholderText: "WebDAV base URL"
                visible: kind.currentIndex === 1
            }
            C.TextField {
                id: user; Layout.fillWidth: true; placeholderText: "WebDAV username"
                visible: kind.currentIndex === 1
            }
            C.TextField {
                id: password; Layout.fillWidth: true; echoMode: C.TextField.Password
                placeholderText: endpointEditor.hasPassword ? "Password (leave blank to keep current)" : "WebDAV password"
                visible: kind.currentIndex === 1
            }
            C.Label {
                Layout.fillWidth: true; wrapMode: Text.Wrap
                text: endpointEditor.error; visible: text.length > 0
            }
            RowLayout {
                C.Button { text: "Remove"; visible: endpointEditor.endpointId !== ""; onClicked: confirmRemoval.open() }
                Item { Layout.fillWidth: true }
                C.Button { text: "Cancel"; onClicked: endpointEditor.close() }
                C.Button {
                    text: "Save"
                    onClicked: {
                        endpointEditor.error = page.bridge.saveEndpoint({
                            id: endpointEditor.endpointId, name: endpointName.text.trim(),
                            backend: kind.currentIndex === 0 ? "local" : "webdav", root: localRoot.text.trim(),
                            webdav_url: url.text.trim(), webdav_user: user.text.trim(), webdav_pass: password.text
                        })
                        if (!endpointEditor.error) endpointEditor.close()
                    }
                }
            }
        }
    }
    C.Dialog {
        id: confirmRemoval
        title: "Remove storage endpoint?"
        anchors.centerIn: C.Overlay.overlay
        modal: true
        standardButtons: C.Dialog.Yes | C.Dialog.No
        C.Label { text: "Only the configuration is removed. Backup files are kept." }
        onAccepted: {
            endpointEditor.error = page.bridge.removeEndpoint(endpointEditor.endpointId)
            if (!endpointEditor.error) endpointEditor.close()
        }
    }
}
