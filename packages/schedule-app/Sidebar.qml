import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import '.'

Rectangle {
    id: sidebar
    required property var host
    readonly property var colors: host.colors
    readonly property alias scroll: sidebarScroll
    color: colors.sidebar
    ScrollView {
        id: sidebarScroll; objectName: 'scheduleSidebarScroll'
        anchors.fill: parent; anchors.margins: 14; contentWidth: availableWidth; clip: true
        ColumnLayout {
            width: sidebarScroll.availableWidth; spacing: 15
            MiniMonth { colors: sidebar.colors; Layout.fillWidth: true; date: sidebar.host.selectedDate; today: sidebar.host.today; onChosen: function(day){sidebar.host.chooseDate(day)} onTaskDropped: function(task,day){sidebar.host.schedule(task,day,task.time||'')} }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 3
                Repeater { model: ['我的一天','收集箱','待重新安排','已完成']; Action {
                    required property string modelData
                    colors: sidebar.colors; Layout.fillWidth: true
                    text: modelData+(modelData==='收集箱'?'   '+sidebar.host.inbox.length:modelData==='待重新安排'?'   '+sidebar.host.overdue.length:'')
                    selected: sidebar.host.section===modelData&&sidebar.host.viewMode==='计划'&&!sidebar.host.query
                    onClicked: sidebar.host.chooseSection(modelData)
                } }
            }
            ColumnLayout {
                objectName: 'calendarFilters'; visible: sidebar.host.calendarView; Layout.fillWidth: true; spacing: 5
                Rectangle { Layout.fillWidth: true; height: 1; color: sidebar.colors.line }
                RowLayout {
                    Layout.fillWidth: true
                    Text { Layout.fillWidth: true; text: '我的日历'; color: sidebar.colors.muted; font.pixelSize: 11 }
                    Action { colors: sidebar.colors; text: sidebar.host.googleState.error?'⚙ !':'⚙'; description: sidebar.host.googleState.error?'日历设置：存在错误':'日历设置'; onClicked: sidebar.host.openGoogleSettings() }
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 5
                    CalendarToggle {
                        colors: sidebar.colors; objectName: 'showLocalCalendar'; Layout.fillWidth: true; checked: sidebar.host.showTasks; text: '本地任务'
                        onToggled: sidebar.host.showTasks=checked
                    }
                    Rectangle { width: 8; height: 8; radius: 3; color: sidebar.colors.accent }
                }
                Repeater {
                    model: (sidebar.host.googleState.calendars||[]).filter(function(c){return (sidebar.host.googleState.selected||[]).indexOf(c.id)>=0})
                    RowLayout {
                        required property var modelData
                        Layout.fillWidth: true; spacing: 5
                        CalendarToggle {
                            colors: sidebar.colors; Layout.fillWidth: true; text: parent.modelData.title
                            checked: sidebar.host.hiddenCalendars.indexOf(parent.modelData.id)<0
                            onToggled: sidebar.host.toggleCalendar(parent.modelData.id)
                        }
                        Rectangle { width: 8; height: 8; radius: 3; color: parent.modelData.color }
                    }
                }
                Action { visible: !sidebar.host.googleState.connected; colors: sidebar.colors; text: '连接 Google 日历'; Layout.fillWidth: true; onClicked: sidebar.host.openGoogleSettings() }
            }
            ColumnLayout {
                objectName: 'unscheduledTasks'; visible: sidebar.host.calendarView&&sidebar.host.inbox.length>0
                Layout.fillWidth: true; spacing: 6
                Rectangle { Layout.fillWidth: true; height: 1; color: sidebar.colors.line }
                Text { text: '待安排  '+sidebar.host.inbox.length; color: sidebar.colors.text; font.pixelSize: 11; font.weight: Font.DemiBold }
                Repeater { model: sidebar.host.inbox; TaskRow { required property var modelData; host: sidebar.host; task: modelData; draggable: true; Layout.fillWidth: true } }
            }
        }
    }
}
