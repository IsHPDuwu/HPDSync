import QtQuick
import QtQuick.Layouts
import RinUI
import "../components"

AppPage {
    id: page
    title: "存储端点"

    function boundTaskCount(endpointId) {
        const list = backendBridge.tasks
        let count = 0
        for (let i = 0; i < list.length; i++) {
            if (list[i].endpoint_id === endpointId) count++
        }
        return count
    }

    extraHeaderItems: [
        Button {
            text: "新增端点"
            icon.name: "ic_fluent_add_20_regular"
            highlighted: true
            enabled: !backendBridge.busy
            onClicked: endpointDialog.openFor(null)
        }
    ]

    Text {
        Layout.fillWidth: true
        typography: Typography.Body
        color: Theme.currentTheme.colors.textSecondaryColor
        wrapMode: Text.Wrap
        text: "集中管理本地备份根目录和 OpenList WebDAV 服务器。WebDAV 连接凭据仅保存在 .env 文件中，不会写入任务配置。"
    }

    Frame {
        Layout.fillWidth: true
        padding: 32
        visible: backendBridge.endpoints.length === 0

        ColumnLayout {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 10
            Icon {
                Layout.alignment: Qt.AlignHCenter
                name: "ic_fluent_storage_20_regular"
                size: 36
                color: Theme.currentTheme.colors.textSecondaryColor
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                typography: Typography.Subtitle
                text: "尚未配置存储端点"
            }
            Button {
                Layout.alignment: Qt.AlignHCenter
                text: "添加存储端点"
                icon.name: "ic_fluent_add_20_regular"
                highlighted: true
                enabled: !backendBridge.busy
                onClicked: endpointDialog.openFor(null)
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: 10
        visible: backendBridge.endpoints.length > 0

        Repeater {
            model: backendBridge.endpoints

            delegate: Frame {
                id: epCard
                required property var modelData
                readonly property bool isWebdav: modelData.backend === "webdav"
                readonly property int taskCount: page.boundTaskCount(modelData.id)

                Layout.fillWidth: true
                padding: 16

                RowLayout {
                    anchors.fill: parent
                    spacing: 16

                    Frame {
                        Layout.preferredWidth: 42
                        Layout.preferredHeight: 42
                        padding: 0
                        radius: 8
                        Icon {
                            anchors.centerIn: parent
                            name: epCard.isWebdav ? "ic_fluent_cloud_20_regular" : "ic_fluent_hard_drive_20_regular"
                            size: 22
                            color: Theme.currentTheme.colors.primaryColor
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Text {
                                typography: Typography.BodyStrong
                                text: epCard.modelData.name
                                elide: Text.ElideRight
                            }

                            InfoBadge {
                                severity: epCard.isWebdav ? Severity.Info : Severity.Success
                                solid: false
                                text: epCard.isWebdav ? "WebDAV" : "本地目录"
                            }

                            InfoBadge {
                                visible: epCard.isWebdav && epCard.modelData.has_password
                                severity: Severity.Success
                                solid: false
                                text: "已配置密码"
                            }

                            InfoBadge {
                                visible: epCard.taskCount > 0
                                severity: Severity.Info
                                solid: false
                                text: epCard.taskCount + " 个关联任务"
                            }

                            Item { Layout.fillWidth: true }
                        }

                        Text {
                            Layout.fillWidth: true
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            elide: Text.ElideMiddle
                            text: epCard.isWebdav
                                  ? ((epCard.modelData.webdav_url || "未配置 Base URL")
                                     + (epCard.modelData.webdav_user ? "  ·  账号：" + epCard.modelData.webdav_user : ""))
                                  : (epCard.modelData.root || "")
                        }
                    }

                    Button {
                        text: "编辑"
                        icon.name: "ic_fluent_edit_20_regular"
                        enabled: !backendBridge.busy
                        onClicked: endpointDialog.openFor(epCard.modelData)
                    }
                }
            }
        }
    }

    dialogs: [
    // 端点新建/编辑对话框
    Dialog {
        id: endpointDialog
        modal: true
        standardButtons: Dialog.NoButton
        footer: Item {}
        implicitWidth: Math.min(540, Math.max(380, page.width - 40))
        implicitHeight: Math.min(460, Math.max(320, page.height - 40))
        title: endpointId ? "编辑存储端点" : "新增存储端点"

        property string endpointId: ""
        property bool hasPassword: false
        property string errorText: ""

        function openFor(endpoint) {
            endpointId = endpoint ? endpoint.id : ""
            epNameField.text = endpoint ? endpoint.name : ""
            backendCombo.currentIndex = endpoint && endpoint.backend === "webdav" ? 1 : 0
            localRootField.text = endpoint && endpoint.root ? endpoint.root : ""
            davUrlField.text = endpoint && endpoint.webdav_url ? endpoint.webdav_url : ""
            davUserField.text = endpoint && endpoint.webdav_user ? endpoint.webdav_user : ""
            davPassField.text = ""
            hasPassword = endpoint ? !!endpoint.has_password : false
            errorText = ""
            open()
        }

        onClosed: davPassField.text = ""

        contentItem: ColumnLayout {
            id: endpointDialogContent
            spacing: 12

            Text {
                Layout.fillWidth: true
                typography: Typography.Subtitle
                text: endpointDialog.title
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { typography: Typography.Caption; text: "端点名称" }
                TextField {
                    id: epNameField
                    Layout.fillWidth: true
                    placeholderText: "例如：移动硬盘 / OpenList 网盘"
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { typography: Typography.Caption; text: "存储类型" }
                ComboBox {
                    id: backendCombo
                    Layout.fillWidth: true
                    model: ["本地目录 (Local)", "OpenList / WebDAV"]
                    enabled: endpointDialog.endpointId === ""
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                visible: backendCombo.currentIndex === 0
                Text { typography: Typography.Caption; text: "本地存储根目录（绝对路径）" }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    TextField {
                        id: localRootField
                        Layout.fillWidth: true
                        placeholderText: "例如：D:\\Backups 或 /mnt/backup"
                    }
                    Button {
                        text: "浏览..."
                        icon.name: "ic_fluent_folder_open_20_regular"
                        onClicked: {
                            const chosen = backendBridge.chooseDirectory(localRootField.text)
                            if (chosen) localRootField.text = chosen
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 10
                visible: backendCombo.currentIndex === 1

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text { typography: Typography.Caption; text: "WebDAV Base URL" }
                    TextField {
                        id: davUrlField
                        Layout.fillWidth: true
                        placeholderText: "https://example.com/dav/backups"
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text { typography: Typography.Caption; text: "用户名" }
                    TextField {
                        id: davUserField
                        Layout.fillWidth: true
                        placeholderText: "WebDAV 账号"
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text { typography: Typography.Caption; text: "密码（写入 .env，不存入 config.json）" }
                    TextField {
                        id: davPassField
                        Layout.fillWidth: true
                        echoMode: TextInput.Password
                        placeholderText: endpointDialog.hasPassword ? "留空以保持当前密码" : "输入 WebDAV 密码"
                    }
                }
            }

            Frame {
                Layout.fillWidth: true
                visible: endpointDialog.errorText.length > 0
                padding: 10
                RowLayout {
                    anchors.fill: parent
                    spacing: 8
                    Icon {
                        name: "ic_fluent_dismiss_circle_20_regular"
                        size: 16
                        color: Theme.currentTheme.colors.systemCriticalColor
                    }
                    Text {
                        Layout.fillWidth: true
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.systemCriticalColor
                        wrapMode: Text.Wrap
                        text: endpointDialog.errorText
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4
                spacing: 8

                Button {
                    text: "移除端点"
                    icon.name: "ic_fluent_delete_20_regular"
                    visible: endpointDialog.endpointId !== ""
                    onClicked: removeEndpointDialog.open()
                }

                Item { Layout.fillWidth: true }

                Button {
                    text: "取消"
                    onClicked: endpointDialog.close()
                }

                Button {
                    text: "保存端点"
                    highlighted: true
                    onClicked: {
                        endpointDialog.errorText = backendBridge.saveEndpoint({
                            id: endpointDialog.endpointId,
                            name: epNameField.text.trim(),
                            backend: backendCombo.currentIndex === 0 ? "local" : "webdav",
                            root: localRootField.text.trim(),
                            webdav_url: davUrlField.text.trim(),
                            webdav_user: davUserField.text.trim(),
                            webdav_pass: davPassField.text
                        })
                        if (!endpointDialog.errorText)
                            endpointDialog.close()
                    }
                }
            }
        }
    },

    Dialog {
        id: removeEndpointDialog
        modal: true
        standardButtons: Dialog.NoButton
        footer: Item {}
        implicitWidth: 380
        implicitHeight: 200

        contentItem: ColumnLayout {
            id: removeEndpointContent
            spacing: 12
            Text {
                typography: Typography.Subtitle
                text: "确认移除该存储端点？"
            }
            Text {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                typography: Typography.Body
                color: Theme.currentTheme.colors.textSecondaryColor
                text: "仅移除端点配置及对应 .env 凭据，不会删除已备份的文件。正在被任务引用的端点无法移除。"
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6
                Item { Layout.fillWidth: true }
                Button { text: "取消"; onClicked: removeEndpointDialog.close() }
                Button {
                    text: "确认移除"
                    highlighted: true
                    onClicked: {
                        endpointDialog.errorText = backendBridge.removeEndpoint(endpointDialog.endpointId)
                        removeEndpointDialog.close()
                        if (!endpointDialog.errorText)
                            endpointDialog.close()
                    }
                }
            }
        }
    }
    ]
}
