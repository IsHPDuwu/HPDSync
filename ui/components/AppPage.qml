import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import RinUI

QQC2.Page {
    id: root
    default property alias content: bodyColumn.data
    property alias extraHeaderItems: headerActions.data
    property alias dialogs: dialogHost.data
    property int maxContentWidth: 980
    property int pagePadding: 36
    property alias contentSpacing: bodyColumn.spacing

    Item { id: dialogHost; visible: false }

    background: Item {}

    header: Item {
        height: root.title !== "" ? 76 : 0

        RowLayout {
            width: Math.min(root.width - root.pagePadding * 2, root.maxContentWidth)
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 8
            spacing: 12

            Text {
                Layout.fillWidth: true
                typography: Typography.Title
                text: root.title
                visible: root.title !== ""
            }

            RowLayout {
                id: headerActions
                spacing: 8
            }
        }
    }

    Flickable {
        id: scroller
        anchors.fill: parent
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        contentWidth: width
        contentHeight: bodyColumn.implicitHeight + 36

        QQC2.ScrollBar.vertical: ScrollBar {}

        ColumnLayout {
            id: bodyColumn
            anchors.top: parent.top
            anchors.topMargin: 12
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(scroller.width - root.pagePadding * 2, root.maxContentWidth)
            spacing: 14
        }
    }
}
