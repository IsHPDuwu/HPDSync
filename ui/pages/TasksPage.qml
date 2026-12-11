import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import RinUI
import "../components"

AppPage {
    id: page
    title: "备份任务"

    function endpointById(endpointId) {
        const list = backendBridge.endpoints
        for (let i = 0; i < list.length; i++) {
            if (list[i].id === endpointId)
                return list[i]
        }
        return null
    }

    function endpointLabel(endpointId) {
        const ep = endpointById(endpointId)
        return ep ? ep.name : "未知端点"
    }

    function endpointIsWebdav(endpointId) {
        const ep = endpointById(endpointId)
        return ep ? ep.backend === "webdav" : false
    }

    function policyLabel(policy) {
        if (policy === "trash") return "回收站归档"
        if (policy === "mirror") return "镜像删除"
        return "保留目标文件"
    }

    function watchedCount() {
        const list = backendBridge.tasks
        let count = 0
        for (let i = 0; i < list.length; i++) {
            if (list[i].watch_enabled) count++
        }
        return count
    }

    extraHeaderItems: [
        Button {
            text: "新建任务"
            icon.name: "ic_fluent_add_20_regular"
            highlighted: true
            enabled: !backendBridge.busy && backendBridge.endpoints.length > 0
            onClicked: taskDialog.openFor(null)
        }
    ]

    // 顶部统计概览
    RowLayout {
        Layout.fillWidth: true
        spacing: 12

        Frame {
            Layout.fillWidth: true
            padding: 16
            RowLayout {
                anchors.fill: parent
                spacing: 14
                Icon {
                    name: "ic_fluent_arrow_sync_20_regular"
                    size: 24
                    color: Theme.currentTheme.colors.primaryColor
                }
                ColumnLayout {
                    spacing: 2
                    Text {
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: "已配置任务"
                    }
                    Text {
                        typography: Typography.Subtitle
                        text: backendBridge.tasks.length.toString()
                    }
                }
                Item { Layout.fillWidth: true }
            }
        }

        Frame {
            Layout.fillWidth: true
            padding: 16
            RowLayout {
                anchors.fill: parent
                spacing: 14
                Icon {
                    name: "ic_fluent_eye_20_regular"
                    size: 24
                    color: Theme.currentTheme.colors.systemSuccessColor
                }
                ColumnLayout {
                    spacing: 2
                    Text {
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: "实时监听中"
                    }
                    Text {
                        typography: Typography.Subtitle
                        text: page.watchedCount().toString()
                    }
                }
                Item { Layout.fillWidth: true }
            }
        }

        Frame {
            Layout.fillWidth: true
            padding: 16
            RowLayout {
                anchors.fill: parent
                spacing: 14
                Icon {
                    name: "ic_fluent_cloud_20_regular"
                    size: 24
                    color: Theme.currentTheme.colors.systemAttentionColor
                }
                ColumnLayout {
                    spacing: 2
                    Text {
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: "存储端点"
                    }
                    Text {
                        typography: Typography.Subtitle
                        text: backendBridge.endpoints.length.toString()
                    }
                }
                Item { Layout.fillWidth: true }
            }
        }
    }

    // 实时同步状态条
    Frame {
        Layout.fillWidth: true
        padding: 16
        visible: backendBridge.busy || backendBridge.lastStatus.length > 0

        ColumnLayout {
            anchors.fill: parent
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                ProgressRing {
                    visible: backendBridge.busy
                    indeterminate: backendBridge.progressTotal === 0
                    from: 0
                    to: Math.max(1, backendBridge.progressTotal)
                    value: backendBridge.progressDone
                    size: 18
                }

                Icon {
                    visible: !backendBridge.busy
                    name: backendBridge.lastSuccess
                          ? "ic_fluent_checkmark_circle_20_regular"
                          : "ic_fluent_warning_20_regular"
                    size: 18
                    color: backendBridge.lastSuccess
                           ? Theme.currentTheme.colors.systemSuccessColor
                           : Theme.currentTheme.colors.systemCautionColor
                }

                Text {
                    Layout.fillWidth: true
                    typography: Typography.BodyStrong
                    text: backendBridge.busy
                          ? ("正在同步：" + backendBridge.activeTaskName)
                          : (backendBridge.lastSuccess ? "最近一次备份已完成" : "最近一次备份存在异常")
                }

                Text {
                    typography: Typography.Caption
                    color: Theme.currentTheme.colors.textSecondaryColor
                    text: backendBridge.busy
                          ? (backendBridge.progressDone + " / " + backendBridge.progressTotal + " 文件")
                          : backendBridge.lastStatus
                }
            }

            ProgressBar {
                Layout.fillWidth: true
                visible: backendBridge.busy
                indeterminate: backendBridge.progressTotal === 0
                from: 0
                to: Math.max(1, backendBridge.progressTotal)
                value: backendBridge.progressDone
            }
        }
    }

    // 无端点提示
    InfoBar {
        Layout.fillWidth: true
        visible: backendBridge.endpoints.length === 0
        severity: Severity.Warning
        closable: false
        title: "尚未配置存储端点"
        text: "请先在左侧「存储端点」页面添加一个本地目录或 OpenList WebDAV 端点，再创建备份任务。"
    }

    // 无任务空状态
    Frame {
        Layout.fillWidth: true
        padding: 32
        visible: backendBridge.endpoints.length > 0 && backendBridge.tasks.length === 0

        ColumnLayout {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 10

            Icon {
                Layout.alignment: Qt.AlignHCenter
                name: "ic_fluent_folder_open_20_regular"
                size: 36
                color: Theme.currentTheme.colors.textSecondaryColor
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                typography: Typography.Subtitle
                text: "还没有备份任务"
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                typography: Typography.Caption
                color: Theme.currentTheme.colors.textSecondaryColor
                text: "为任意本地目录配置增量备份任务，支持多目标、定时调度和实时文件监听。"
            }
            Button {
                Layout.alignment: Qt.AlignHCenter
                Layout.topMargin: 6
                text: "创建第一个备份任务"
                icon.name: "ic_fluent_add_20_regular"
                highlighted: true
                enabled: !backendBridge.busy
                onClicked: taskDialog.openFor(null)
            }
        }
    }

    // 任务卡片列表
    ColumnLayout {
        Layout.fillWidth: true
        spacing: 10
        visible: backendBridge.tasks.length > 0

        Repeater {
            model: backendBridge.tasks

            delegate: Frame {
                id: taskCard
                required property var modelData
                readonly property bool isRunning: backendBridge.busy && backendBridge.activeTaskId === modelData.id
                readonly property bool isWebdav: page.endpointIsWebdav(modelData.endpoint_id)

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
                            name: taskCard.isWebdav ? "ic_fluent_cloud_sync_20_regular" : "ic_fluent_hard_drive_20_regular"
                            size: 22
                            color: taskCard.isRunning
                                   ? Theme.currentTheme.colors.primaryColor
                                   : Theme.currentTheme.colors.textColor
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
                                text: taskCard.modelData.name
                                elide: Text.ElideRight
                            }

                            InfoBadge {
                                visible: taskCard.isRunning
                                severity: Severity.Info
                                text: "同步中"
                            }

                            InfoBadge {
                                visible: taskCard.modelData.watch_enabled
                                severity: Severity.Success
                                solid: false
                                text: "实时监听"
                            }

                            InfoBadge {
                                visible: taskCard.modelData.interval_minutes > 0
                                severity: Severity.Info
                                solid: false
                                text: "每 " + taskCard.modelData.interval_minutes + " 分钟"
                            }

                            InfoBadge {
                                visible: taskCard.modelData.delete_policy === "mirror"
                                severity: Severity.Warning
                                solid: false
                                text: "镜像"
                            }

                            Item { Layout.fillWidth: true }
                        }

                        Text {
                            Layout.fillWidth: true
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            elide: Text.ElideMiddle
                            text: taskCard.modelData.source
                                  + "  →  "
                                  + page.endpointLabel(taskCard.modelData.endpoint_id)
                                  + (taskCard.modelData.subdirectory ? " / " + taskCard.modelData.subdirectory : "")
                        }

                        Text {
                            Layout.fillWidth: true
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            opacity: 0.8
                            text: {
                                const parts = ["删除策略：" + page.policyLabel(taskCard.modelData.delete_policy)]
                                if (taskCard.modelData.strict_hash) parts.push("SHA-256 严格校验")
                                if (taskCard.modelData.verify_remote) parts.push("校验目标大小")
                                if (taskCard.modelData.exclusions && taskCard.modelData.exclusions.length > 0)
                                    parts.push(taskCard.modelData.exclusions.length + " 条排除规则")
                                return parts.join("  ·  ")
                            }
                        }
                    }

                    RowLayout {
                        spacing: 8

                        Button {
                            text: taskCard.isRunning ? "运行中" : "立即运行"
                            icon.name: "ic_fluent_play_20_regular"
                            highlighted: true
                            enabled: !backendBridge.busy
                            onClicked: backendBridge.runTask(taskCard.modelData.id)
                        }

                        Button {
                            text: "编辑"
                            icon.name: "ic_fluent_edit_20_regular"
                            enabled: !backendBridge.busy
                            onClicked: taskDialog.openFor(taskCard.modelData)
                        }
                    }
                }
            }
        }
    }

    dialogs: [
    // 任务新建/编辑对话框
    Dialog {
        id: taskDialog
        modal: true
        standardButtons: Dialog.NoButton
        footer: Item {}
        implicitWidth: Math.min(580, Math.max(380, page.width - 40))
        implicitHeight: Math.min(620, Math.max(360, page.height - 40))
        title: taskId ? "编辑备份任务" : "新建备份任务"

        property string taskId: ""
        property string errorText: ""

        function openFor(task) {
            taskId = task ? task.id : ""
            nameField.text = task ? task.name : ""
            sourceField.text = task ? task.source : ""
            subDirField.text = task ? task.subdirectory : ""
            let epIndex = 0
            if (task) {
                const eps = backendBridge.endpoints
                for (let i = 0; i < eps.length; i++) {
                    if (eps[i].id === task.endpoint_id) {
                        epIndex = i
                        break
                    }
                }
            }
            endpointCombo.currentIndex = backendBridge.endpoints.length > 0 ? epIndex : -1
            const policies = ["keep", "trash", "mirror"]
            policyCombo.currentIndex = task ? Math.max(0, policies.indexOf(task.delete_policy)) : 0
            intervalSpin.value = task ? task.interval_minutes : 0
            exclusionsArea.text = task && task.exclusions ? task.exclusions.join("\n") : ""
            strictCheck.checked = task ? !!task.strict_hash : false
            verifyCheck.checked = task ? !!task.verify_remote : false
            watchSwitch.checked = task ? !!task.watch_enabled : false
            errorText = ""
            open()
        }

        function selectedEndpoint() {
            const idx = endpointCombo.currentIndex
            if (idx < 0 || idx >= backendBridge.endpoints.length) return null
            return backendBridge.endpoints[idx]
        }

        contentItem: ColumnLayout {
            id: taskDialogContent
            spacing: 12

            Text {
                Layout.fillWidth: true
                typography: Typography.Subtitle
                text: taskDialog.title
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { typography: Typography.Caption; text: "任务名称" }
                TextField {
                    id: nameField
                    Layout.fillWidth: true
                    placeholderText: "例如：工作文档 → OpenList"
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { typography: Typography.Caption; text: "本地源目录（仅只读扫描，不修改源文件）" }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    TextField {
                        id: sourceField
                        Layout.fillWidth: true
                        placeholderText: "选择或输入本地源目录绝对路径"
                    }
                    Button {
                        text: "浏览..."
                        icon.name: "ic_fluent_folder_open_20_regular"
                        onClicked: {
                            const chosen = backendBridge.chooseDirectory(sourceField.text)
                            if (chosen) sourceField.text = chosen
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text { typography: Typography.Caption; text: "目标存储端点" }
                    ComboBox {
                        id: endpointCombo
                        Layout.fillWidth: true
                        model: backendBridge.endpoints
                        textRole: "name"
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text { typography: Typography.Caption; text: "相对子目录" }
                    TextField {
                        id: subDirField
                        Layout.fillWidth: true
                        placeholderText: {
                            const ep = taskDialog.selectedEndpoint()
                            return ep && ep.backend === "webdav"
                                   ? "必填，如 backups/laptop"
                                   : "留空则直接备份到端点根目录"
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text { typography: Typography.Caption; text: "源文件删除策略" }
                    ComboBox {
                        id: policyCombo
                        Layout.fillWidth: true
                        model: ["保留目标文件 (keep)", "归档到回收站 (trash)", "镜像永久删除 (mirror)"]
                    }
                }

                ColumnLayout {
                    spacing: 4
                    Text { typography: Typography.Caption; text: "定时周期（分钟，0 = 仅手动）" }
                    SpinBox {
                        id: intervalSpin
                        from: 0
                        to: 10080
                        editable: true
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { typography: Typography.Caption; text: "排除规则（类 .gitignore 语法，每行一条）" }
                QQC2.ScrollView {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 84
                    clip: true
                    TextArea {
                        id: exclusionsArea
                        placeholderText: "例如：\nnode_modules/\n*.tmp\n.git/"
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 16
                CheckBox { id: strictCheck; text: "SHA-256 严格哈希校验" }
                CheckBox { id: verifyCheck; text: "上传前校验目标文件大小" }
            }

            Frame {
                Layout.fillWidth: true
                padding: 12
                RowLayout {
                    anchors.fill: parent
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text { typography: Typography.Body; text: "实时监听文件变化" }
                        Text {
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            text: "检测到变动后静默等待 5 秒无新变化再自动触发增量备份"
                        }
                    }
                    Switch { id: watchSwitch }
                }
            }

            Frame {
                Layout.fillWidth: true
                visible: taskDialog.errorText.length > 0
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
                        text: taskDialog.errorText
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4
                spacing: 8

                Button {
                    text: "删除任务"
                    icon.name: "ic_fluent_delete_20_regular"
                    visible: taskDialog.taskId !== ""
                    onClicked: removeTaskDialog.open()
                }

                Item { Layout.fillWidth: true }

                Button {
                    text: "取消"
                    onClicked: taskDialog.close()
                }

                Button {
                    text: "保存任务"
                    highlighted: true
                    onClicked: {
                        const ep = taskDialog.selectedEndpoint()
                        const policyKeys = ["keep", "trash", "mirror"]
                        const lines = exclusionsArea.text.split("\n")
                            .map(s => s.trim())
                            .filter(s => s.length > 0)
                        taskDialog.errorText = backendBridge.saveTask({
                            id: taskDialog.taskId,
                            name: nameField.text.trim(),
                            source: sourceField.text.trim(),
                            endpoint_id: ep ? ep.id : "",
                            subdirectory: subDirField.text.trim(),
                            delete_policy: policyKeys[policyCombo.currentIndex] || "keep",
                            interval_minutes: intervalSpin.value,
                            exclusions: lines,
                            strict_hash: strictCheck.checked,
                            verify_remote: verifyCheck.checked,
                            watch_enabled: watchSwitch.checked
                        })
                        if (!taskDialog.errorText)
                            taskDialog.close()
                    }
                }
            }
        }
    },

    // 删除任务确认框
    Dialog {
        id: removeTaskDialog
        modal: true
        standardButtons: Dialog.NoButton
        footer: Item {}
        implicitWidth: 380
        implicitHeight: 190

        contentItem: ColumnLayout {
            id: removeTaskContent
            spacing: 12
            Text {
                typography: Typography.Subtitle
                text: "确认删除该备份任务？"
            }
            Text {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                typography: Typography.Body
                color: Theme.currentTheme.colors.textSecondaryColor
                text: "仅移除任务配置，目标位置已备份的文件不会被删除。"
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6
                Item { Layout.fillWidth: true }
                Button { text: "取消"; onClicked: removeTaskDialog.close() }
                Button {
                    text: "确认删除"
                    highlighted: true
                    onClicked: {
                        taskDialog.errorText = backendBridge.removeTask(taskDialog.taskId)
                        removeTaskDialog.close()
                        if (!taskDialog.errorText)
                            taskDialog.close()
                    }
                }
            }
        }
    }
    ]
}
