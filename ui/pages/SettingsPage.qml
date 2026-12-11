import QtQuick
import QtQuick.Layouts
import RinUI
import "../components"

AppPage {
    id: page
    title: "设置"

    property string saveFeedback: ""
    property bool saveOk: true

    // 外观
    Text {
        Layout.fillWidth: true
        typography: Typography.BodyStrong
        text: "外观"
    }

    SettingCard {
        Layout.fillWidth: true
        title: "应用主题"
        description: "选择跟随系统主题，或手动固定为浅色 / 深色模式"
        icon.name: "ic_fluent_dark_theme_20_regular"

        ComboBox {
            id: themeCombo
            Layout.preferredWidth: 140
            model: ["跟随系统", "浅色", "深色"]
            Component.onCompleted: {
                const current = Theme.getTheme()
                if (current === Theme.mode.Light) currentIndex = 1
                else if (current === Theme.mode.Dark) currentIndex = 2
                else currentIndex = 0
            }
            onActivated: function(index) {
                if (index === 1) Theme.setTheme(Theme.mode.Light)
                else if (index === 2) Theme.setTheme(Theme.mode.Dark)
                else Theme.setTheme(Theme.mode.Auto)
            }
        }
    }

    // 备份安全与性能
    Text {
        Layout.fillWidth: true
        Layout.topMargin: 8
        typography: Typography.BodyStrong
        text: "备份安全与性能"
    }

    SettingCard {
        Layout.fillWidth: true
        title: "允许镜像任务永久删除目标文件"
        description: "关闭时，策略为 mirror 的任务会自动降级为 keep；同时仍受 50% 异常删除熔断保护"
        icon.name: "ic_fluent_shield_20_regular"

        Switch {
            id: mirrorSwitch
            checked: backendBridge.settings.allow_mirror_delete
        }
    }

    SettingCard {
        Layout.fillWidth: true
        title: "允许非原子 WebDAV 替换"
        description: "仅在远端挂载不支持 MOVE 且可接受上传中断导致旧备份丢失时开启"
        icon.name: "ic_fluent_warning_20_regular"

        Switch {
            id: fallbackSwitch
            checked: backendBridge.settings.allow_non_atomic_webdav_replace
        }
    }

    SettingCard {
        Layout.fillWidth: true
        title: "并发上传任务数"
        description: "同步时的最大并发文件传输数（范围 1 ~ 32，默认 4）"
        icon.name: "ic_fluent_flash_20_regular"

        SpinBox {
            id: concurrencySpin
            from: 1
            to: 32
            value: backendBridge.settings.concurrency
            editable: true
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 12

        Button {
            text: "保存设置"
            icon.name: "ic_fluent_save_20_regular"
            highlighted: true
            enabled: !backendBridge.busy
            onClicked: {
                const err = backendBridge.saveSettings({
                    allow_mirror_delete: mirrorSwitch.checked,
                    allow_non_atomic_webdav_replace: fallbackSwitch.checked,
                    concurrency: concurrencySpin.value
                })
                page.saveOk = !err
                page.saveFeedback = err || "设置已保存"
            }
        }

        Text {
            visible: page.saveFeedback.length > 0
            typography: Typography.Caption
            color: page.saveOk
                   ? Theme.currentTheme.colors.systemSuccessColor
                   : Theme.currentTheme.colors.systemCriticalColor
            text: page.saveFeedback
        }

        Item { Layout.fillWidth: true }
    }

    // 数据与程序
    Text {
        Layout.fillWidth: true
        Layout.topMargin: 8
        typography: Typography.BodyStrong
        text: "数据与程序"
    }

    SettingCard {
        Layout.fillWidth: true
        title: "应用数据目录"
        description: backendBridge.dataDir
        icon.name: "ic_fluent_database_20_regular"

        Button {
            text: "打开目录"
            icon.name: "ic_fluent_folder_open_20_regular"
            onClicked: backendBridge.openDataDir()
        }
    }

    SettingCard {
        Layout.fillWidth: true
        title: "退出程序"
        description: "关闭窗口默认最小化到系统托盘，点击此处可完全退出后台调度与文件监听"
        icon.name: "ic_fluent_power_20_regular"

        Button {
            text: "退出 HPDSync"
            enabled: !backendBridge.busy
            onClicked: backendBridge.quit()
        }
    }
}
