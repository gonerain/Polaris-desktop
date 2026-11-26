import QtQuick
import QtQuick.Controls.Basic

CheckBox {
    id: toggle
    required property var colors
    implicitHeight: 32
    opacity: enabled?1:.5
    indicator: Rectangle {
        x: 2; y: (toggle.height-height)/2; width: 17; height: 17; radius: 4
        color: toggle.checked?toggle.colors.accent:toggle.colors.raised
        border.color: toggle.visualFocus?toggle.colors.accent:toggle.colors.line
        Text { anchors.centerIn: parent; text: '✓'; visible: toggle.checked; color: toggle.colors.onAccent; font.pixelSize: 11 }
    }
    contentItem: Text {
        text: toggle.text; textFormat: Text.PlainText; leftPadding: 28
        verticalAlignment: Text.AlignVCenter; color: toggle.colors.text; font.pixelSize: 12; elide: Text.ElideRight
    }
}
