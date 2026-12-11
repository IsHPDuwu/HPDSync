import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import RinUI
import "../components"

AppPage {
    id: page
    title: "运行日志"

    property string keyword: ""
    property string levelFilter: "ALL"

    function filteredLogs() {
        const lines = backendBridge.logLines
        const kw = keyword.trim().toLowerCase()
        const lvl = levelFilter
        const out = []
        for (let i = 0; i < lines.length; i++) {
            const line = lines[i]
            if (lvl !== "ALL" && line.indexOf("| " + lvl) === -1)
                continue
            if (kw.length > 0 && line.toLowerCase().indexOf(kw) === -1)
                continue
            out.push(line)
        }
        return out.join("\n")
    }

    extraHeaderItems: [
        Button {
            text: "复制日志"
            icon.name: "ic_fluent_copy_20_regular"
            onClicked: backendBridge.copyText(logOutput.text)
        },
        Button {
            text: "清空显示"
            icon.name: "ic_fluent_broom_20_regular"
            onClicked: backendBridge.clearLogs()
        },
        Button {
            text: "日志目录"
            icon.name: "ic_fluent_folder_open_20_regular"
            onClicked: backendBridge.openDataDir()
        }
    ]

    RowLayout {
        Layout.fillWidth: true
        spacing: 10

        TextField {
            Layout.fillWidth: true
            placeholderText: "按关键词筛选日志..."
            onTextChanged: page.keyword = text
        }

        ComboBox {
            Layout.preferredWidth: 150
            model: ["全部级别", "INFO", "WARNING", "ERROR"]
            onCurrentIndexChanged: {
                const map = ["ALL", "INFO", "WARNING", "ERROR"]
                page.levelFilter = map[currentIndex] || "ALL"
            }
        }
    }

    Frame {
        Layout.fillWidth: true
        Layout.preferredHeight: Math.max(360, page.height - 210)
        padding: 12

        QQC2.ScrollView {
            anchors.fill: parent
            clip: true

            TextArea {
                id: logOutput
                readOnly: true
                wrapMode: Text.WrapAnywhere
                text: page.filteredLogs()
                placeholderText: "暂无日志记录，运行备份任务后将在此实时输出。"
                font.family: "Consolas, Cascadia Mono, monospace"
                font.pixelSize: 12

                Component.onCompleted: cursorPosition = length
                onTextChanged: cursorPosition = length
            }
        }
    }
}
