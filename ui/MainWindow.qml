import QtQuick
import QtQuick.Layouts
import RinUI

FluentWindow {
    id: window
    title: "HPDSync"
    width: 1060
    height: 720
    minimumWidth: 760
    minimumHeight: 540
    visible: false

    defaultPage: Qt.resolvedUrl("pages/TasksPage.qml")

    navigationItems: [
        {
            title: "备份任务",
            icon: "ic_fluent_arrow_sync_20_regular",
            page: Qt.resolvedUrl("pages/TasksPage.qml")
        },
        {
            title: "存储端点",
            icon: "ic_fluent_cloud_20_regular",
            page: Qt.resolvedUrl("pages/EndpointsPage.qml")
        },
        {
            title: "运行日志",
            icon: "ic_fluent_document_text_20_regular",
            page: Qt.resolvedUrl("pages/LogsPage.qml")
        },
        {
            title: "设置",
            icon: "ic_fluent_settings_20_regular",
            page: Qt.resolvedUrl("pages/SettingsPage.qml"),
            position: Position.Bottom
        }
    ]

    titleBarArea: RowLayout {
        spacing: 8
        Layout.alignment: Qt.AlignVCenter | Qt.AlignRight

        Frame {
            visible: backendBridge.busy
            padding: 4
            leftPadding: 10
            rightPadding: 10
            radius: 12

            RowLayout {
                spacing: 6
                ProgressRing {
                    indeterminate: backendBridge.progressTotal === 0
                    from: 0
                    to: Math.max(1, backendBridge.progressTotal)
                    value: backendBridge.progressDone
                    size: 14
                }
                Text {
                    typography: Typography.Caption
                    text: backendBridge.activeTaskName
                          + (backendBridge.progressTotal > 0
                             ? " (" + backendBridge.progressDone + "/" + backendBridge.progressTotal + ")"
                             : " 同步中...")
                }
            }
        }

        ToolButton {
            flat: true
            icon.name: Theme.isDark() ? "ic_fluent_weather_sunny_20_regular" : "ic_fluent_weather_moon_20_regular"
            onClicked: Theme.toggleMode()
            ToolTip.visible: hovered
            ToolTip.text: Theme.isDark() ? "切换到浅色模式" : "切换到深色模式"
        }

        ToolButton {
            flat: true
            icon.name: "ic_fluent_power_20_regular"
            enabled: !backendBridge.busy
            onClicked: backendBridge.quit()
            ToolTip.visible: hovered
            ToolTip.text: "退出 HPDSync"
        }
    }

    onClosing: function(event) {
        event.accepted = false
        if (hasTray)
            hide()
        else
            backendBridge.quit()
    }

    onVisibilityChanged: function(currentVisibility) {
        if (hasTray && currentVisibility === Window.Minimized)
            hide()
    }

    Connections {
        target: backendBridge
        function onCompleted(ok, message) {
            window.floatLayer.createInfoBar({
                title: ok ? "备份完成" : "备份需要注意",
                text: message,
                severity: ok ? Severity.Success : Severity.Warning,
                position: Position.BottomRight,
                timeout: 4500,
                closable: true
            })
        }
    }
}
