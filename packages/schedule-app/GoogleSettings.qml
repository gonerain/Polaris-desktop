import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
import '.'

Popup {
    id: settings
    required property var host
    readonly property var colors: host.colors
    readonly property var google: host.googleState
    property var selected: []
    property bool changingConnection: false
    property bool showInstructions: false
    parent: Overlay.overlay; anchors.centerIn: parent
    width: Math.min(440,host.width-24); height: Math.min(560,host.height-24)
    padding: 20; modal: true
    onOpened: {selected=(google.selected||[]).slice();changingConnection=false;showInstructions=false}
    background: Rectangle { color: settings.colors.surface; radius: 14; border.color: settings.colors.line }
    FileDialog { id: picker; title: '选择桌面 OAuth 客户端 JSON'; nameFilters: ['JSON (*.json)']; onAccepted: clientPath.text=selectedFile.toString() }
    ScrollView {
        anchors.fill: parent; contentWidth: availableWidth; clip: true
        ColumnLayout {
            width: parent.width; spacing: 14
            RowLayout {
                Layout.fillWidth: true
                Text { Layout.fillWidth: true; text: 'Google 日历'; color: settings.colors.text; font.pixelSize: 19; font.weight: Font.DemiBold }
                Action { colors: settings.colors; text: '×'; description: '关闭日历设置'; onClicked: settings.close() }
            }
            Text { Layout.fillWidth: true; text: settings.google.authorizing?'等待浏览器授权':settings.google.connected?(settings.google.eventWriteAuthorized?'已连接 · 事件读写':'已连接 · 只读授权'):'尚未连接'; color: settings.colors.accent; font.pixelSize: 12; wrapMode: Text.Wrap }
            Text { objectName: 'googleSettingsError'; Layout.fillWidth: true; text: settings.host.googleError||settings.google.error||''; visible: !!text; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: settings.colors.error; font.pixelSize: 11 }
            ColumnLayout {
                visible: !!settings.google.authorizing; Layout.fillWidth: true
                Text { Layout.fillWidth: true; text: '请在浏览器中完成授权，也可以取消后重新连接。'; color: settings.colors.muted; font.pixelSize: 12; wrapMode: Text.Wrap }
                Action { colors: settings.colors; text: '打开授权页面'; visible: !!settings.google.authUrl; onClicked: Qt.openUrlExternally(settings.google.authUrl) }
                Action { colors: settings.colors; text: '取消授权'; onClicked: settings.host.write('google_cancel',{}) }
            }
            ColumnLayout {
                objectName: 'googleConnectionForm'; visible: !settings.google.authorizing&&(!settings.google.connected||settings.changingConnection); Layout.fillWidth: true; spacing: 10
                Text { text: '桌面 OAuth 客户端'; color: settings.colors.muted; font.pixelSize: 11 }
                RowLayout {
                    Layout.fillWidth: true
                    Field { id: clientPath; objectName: 'googleClientPath'; colors: settings.colors; Layout.fillWidth: true; Layout.minimumWidth: 0; placeholderText: '客户端 JSON 文件' }
                    Action { colors: settings.colors; text: '选择'; enabled: !settings.google.busy; onClicked: picker.open() }
                }
                Action { colors: settings.colors; text: '连接 Google'; primary: true; enabled: !settings.google.busy; onClicked: settings.host.write('google_connect',{client_file:clientPath.text}) }
            }
            ColumnLayout {
                visible: !!settings.google.connected&&!settings.google.authorizing; Layout.fillWidth: true; spacing: 10
                Action { colors: settings.colors; text: '授权事件读写'; visible: !settings.google.eventWriteAuthorized; enabled: !settings.google.busy; onClicked: settings.host.write('google_reauthorize',{}) }
                Text { text: '同步的日历'; color: settings.colors.muted; font.pixelSize: 11 }
                Repeater {
                    model: settings.google.calendars||[]
                    CalendarToggle {
                        colors: settings.colors
                        required property var modelData
                        Layout.fillWidth: true; enabled: !settings.google.busy
                        checked: settings.selected.indexOf(modelData.id)>=0
                        onToggled: {var a=settings.selected.filter(function(id){return id!==modelData.id});if(checked)a.push(modelData.id);settings.selected=a}
                        text: modelData.title
                    }
                }
                RowLayout {
                    Action { colors: settings.colors; text: '保存选择'; enabled: !settings.google.busy; onClicked: settings.host.write('google_select',{calendar_ids:settings.selected}) }
                    Action { colors: settings.colors; text: '立即同步'; enabled: !settings.google.busy; onClicked: settings.host.write('google_sync',{}) }
                }
                Text { Layout.fillWidth: true; text: settings.google.busy?'正在处理…':settings.google.lastSync?'最近同步 '+Qt.formatDateTime(new Date(settings.google.lastSync),'yyyy-MM-dd HH:mm'):'尚未同步'; color: settings.colors.muted; font.pixelSize: 11; wrapMode: Text.Wrap }
                Rectangle { Layout.fillWidth: true; height: 1; color: settings.colors.line }
                RowLayout {
                    Action { colors: settings.colors; text: settings.changingConnection?'收起连接配置':'更换连接'; enabled: !settings.google.busy; onClicked: settings.changingConnection=!settings.changingConnection }
                    Action { colors: settings.colors; text: '断开连接'; enabled: !settings.google.busy; onClicked: settings.host.write('google_disconnect',{}) }
                }
            }
            Action { colors: settings.colors; text: settings.showInstructions?'收起连接说明':'连接说明'; onClicked: settings.showInstructions=!settings.showInstructions }
            ColumnLayout {
                visible: settings.showInstructions; Layout.fillWidth: true; spacing: 8
                Text { Layout.fillWidth: true; text: '首次连接需在 Google Cloud 启用 Calendar API，创建桌面 OAuth 客户端并下载 JSON；测试模式需加入测试用户。申请日历列表读取与事件读写权限。同步过去 90 天至未来一年，运行时每 5 分钟刷新。'; wrapMode: Text.Wrap; color: settings.colors.muted; font.pixelSize: 11 }
                Action { colors: settings.colors; text: 'Google Cloud 配置'; onClicked: Qt.openUrlExternally('https://console.cloud.google.com/apis/credentials') }
            }
        }
    }
}
