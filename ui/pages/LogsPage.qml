import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import RinUI 1.0 as R

ColumnLayout {
    id: page
    required property QtObject bridge
    R.Text { text: "Activity log"; font.pixelSize: 22 }
    C.ScrollView {
        Layout.fillWidth: true
        Layout.fillHeight: true
        C.TextArea { id: output; readOnly: true; font.family: "monospace"; wrapMode: Text.WrapAnywhere }
    }
    Connections {
        target: page.bridge
        function onLog(line) {
            output.text = (output.text + line + "\n").slice(-60000)
            output.cursorPosition = output.length
        }
    }
}
