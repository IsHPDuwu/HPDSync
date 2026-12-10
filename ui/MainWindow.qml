import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import RinUI 1.0 as R
import "pages"

R.ApplicationWindow {
    id: window
    title: "HPDSync"
    width: 920
    height: 680
    minimumWidth: 540
    minimumHeight: 480
    visible: false
    onClosing: function(event) {
        event.accepted = false
        if (hasTray)
            hide()
        else
            backendBridge.quit()
    }
    onVisibilityChanged: {
        if (hasTray && visibility === Window.Minimized)
            hide()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 12
        RowLayout {
            Layout.fillWidth: true
            R.Text { text: "HPDSync"; font.pixelSize: 30; font.bold: true }
            R.Text { text: "LOCAL + OPENLIST BACKUP"; opacity: 0.65; Layout.fillWidth: true }
            R.Button { text: "Quit"; onClicked: backendBridge.quit() }
        }
        C.TabBar {
            id: tabs
            Layout.fillWidth: true
            C.TabButton { text: "Tasks" }
            C.TabButton { text: "Activity" }
            C.TabButton { text: "Settings" }
        }
        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: tabs.currentIndex
            TasksPage { bridge: backendBridge }
            LogsPage { bridge: backendBridge }
            SettingsPage { bridge: backendBridge }
        }
    }
}
