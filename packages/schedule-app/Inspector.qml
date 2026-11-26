import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import '.'

Rectangle {
    id: inspector
    required property var host
    readonly property var colors: host.colors
    readonly property var item: host.detail||({})
    readonly property var draft: host.draft
    readonly property bool viewingEvent: !!item.googleEvent&&!host.formEditing
    color: colors.surface
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 16; spacing: 12
        RowLayout {
            Layout.fillWidth: true
            Text { Layout.fillWidth: true; text: inspector.viewingEvent?'日历事件':inspector.item.id?'编辑': '新建'; color: inspector.colors.muted; font.pixelSize: 12 }
            Action { colors: inspector.colors; text: '×'; description: '关闭详情'; objectName: 'closeInspector'; enabled: !inspector.host.saving; onClicked: inspector.host.closeDetail() }
        }
        ScrollView {
            Layout.fillWidth: true; Layout.fillHeight: true; contentWidth: availableWidth; clip: true
            ColumnLayout {
                width: parent.width; spacing: 12
                ColumnLayout {
                    visible: inspector.viewingEvent; Layout.fillWidth: true; spacing: 12
                    Text { Layout.fillWidth: true; text: inspector.item.title||''; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: inspector.colors.text; font.pixelSize: 21; font.weight: Font.DemiBold }
                    Text { Layout.fillWidth: true; text: inspector.item.detailTime||''; wrapMode: Text.Wrap; color: inspector.colors.accent; font.pixelSize: 12 }
                    Text { Layout.fillWidth: true; text: (inspector.item.calendarTitle||'')+(!inspector.item.editable?' · 只读':''); textFormat: Text.PlainText; wrapMode: Text.Wrap; color: inspector.colors.muted; font.pixelSize: 11 }
                    Text { Layout.fillWidth: true; visible: !!inspector.item.location; text: inspector.item.location||''; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: inspector.colors.text; font.pixelSize: 12 }
                    TextArea { Layout.fillWidth: true; visible: !!inspector.item.description; text: inspector.item.description||''; textFormat: TextEdit.PlainText; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; color: inspector.colors.text; font.pixelSize: 12; background: Item {} }
                    RowLayout {
                        visible: !!inspector.item.editable; Layout.fillWidth: true
                        Action { objectName: 'editGoogleEvent'; colors: inspector.colors; text: '编辑'; primary: true; enabled: !inspector.host.saving&&!!inspector.host.googleState.eventWriteAuthorized; onClicked: inspector.host.startEditing() }
                        Item { Layout.fillWidth: true }
                        Action { objectName: 'deleteGoogleEvent'; colors: inspector.colors; text: '删除'; enabled: !inspector.host.saving&&!!inspector.host.googleState.eventWriteAuthorized&&!inspector.host.googleState.busy; onClicked: inspector.host.confirmDelete() }
                    }
                    Text { visible: !!inspector.item.editable&&!inspector.host.googleState.eventWriteAuthorized; Layout.fillWidth: true; text: '编辑需要事件读写授权'; color: inspector.colors.muted; font.pixelSize: 11; wrapMode: Text.Wrap }
                    Action { colors: inspector.colors; text: '在 Google Calendar 中查看'; visible: !!inspector.item.url; onClicked: Qt.openUrlExternally(inspector.item.url) }
                }
                ColumnLayout {
                    visible: !inspector.viewingEvent; enabled: !inspector.host.saving; Layout.fillWidth: true; spacing: 12
                    Field { colors: inspector.colors; Layout.fillWidth: true; objectName: 'taskTitle'; text: inspector.draft.title||''; placeholderText: '标题'; font.pixelSize: 17; onTextEdited: inspector.host.changeDraft('title',text) }
                    Text { Layout.fillWidth: true; visible: !!text; text: inspector.host.fieldErrors.title||''; color: inspector.colors.error; font.pixelSize: 11; wrapMode: Text.Wrap }
                    Text { visible: !inspector.item.id; text: '保存到'; color: inspector.colors.muted; font.pixelSize: 11 }
                    ComboBox {
                        id: destination; objectName: 'saveDestination'; visible: !inspector.item.id; Layout.fillWidth: true
                        model: [{id:'',title:'本地任务'}].concat(inspector.host.writableCalendars.map(function(c){return {id:c.id,title:'Google · '+c.title}}))
                        textRole: 'title'; valueRole: 'id'; currentIndex: model.findIndex(function(c){return c.id===(inspector.draft.calendarId||'')})
                        onActivated: inspector.host.chooseSaveTarget(currentValue)
                        palette.window: inspector.colors.surface; palette.windowText: inspector.colors.text
                        palette.button: inspector.colors.raised; palette.buttonText: inspector.colors.text
                        palette.base: inspector.colors.surface; palette.text: inspector.colors.text
                        palette.mid: inspector.colors.hover; palette.dark: inspector.colors.muted
                        palette.light: inspector.colors.selected; palette.midlight: inspector.colors.hover
                        palette.highlight: inspector.colors.accent; palette.highlightedText: inspector.colors.text
                    }
                    Text { visible: !!inspector.item.googleEvent; Layout.fillWidth: true; text: inspector.item.calendarTitle||''; textFormat: Text.PlainText; color: inspector.colors.muted; font.pixelSize: 11; elide: Text.ElideRight }
                    Text { Layout.fillWidth: true; visible: inspector.host.googleDraft&&!inspector.host.googleState.eventWriteAuthorized; text: '请在日历设置中授权事件读写'; color: inspector.colors.error; wrapMode: Text.Wrap; font.pixelSize: 11 }
                    Text { text: inspector.host.googleDraft?'开始 · 本机时间':'安排'; color: inspector.colors.muted; font.pixelSize: 11 }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 6
                        Field { colors: inspector.colors; objectName: 'taskDate'; Layout.fillWidth: true; Layout.minimumWidth: 0; text: inspector.draft.date||''; placeholderText: inspector.host.googleDraft?'YYYY-MM-DD':'日期 · 可留空'; onTextEdited: inspector.host.changeDraft('date',text||null) }
                        Field { colors: inspector.colors; objectName: 'taskTime'; Layout.preferredWidth: 82; enabled: !!inspector.draft.date; text: inspector.draft.time||''; placeholderText: inspector.host.googleDraft?'HH:mm':'时间可选'; onTextEdited: inspector.host.changeDraft('time',text) }
                    }
                    Text { Layout.fillWidth: true; visible: !!text; text: inspector.host.fieldErrors.date||inspector.host.fieldErrors.time||''; color: inspector.colors.error; wrapMode: Text.Wrap; font.pixelSize: 11 }
                    RowLayout {
                        visible: !inspector.host.googleDraft
                        Action { colors: inspector.colors; text: '今天'; onClicked: inspector.host.changeDraft('date',inspector.host.today) }
                        Action { colors: inspector.colors; text: '明天'; onClicked: inspector.host.tomorrowDraft() }
                        Action { colors: inspector.colors; text: '收集箱'; onClicked: inspector.host.changeDraft('date',null) }
                    }
                    Text { visible: inspector.host.googleDraft; text: '结束'; color: inspector.colors.muted; font.pixelSize: 11 }
                    RowLayout {
                        visible: inspector.host.googleDraft; Layout.fillWidth: true; spacing: 6
                        Field { objectName: 'newEventEndDate'; colors: inspector.colors; Layout.fillWidth: true; Layout.minimumWidth: 0; text: inspector.draft.endDate||''; placeholderText: 'YYYY-MM-DD'; onTextEdited: inspector.host.changeDraft('endDate',text) }
                        Field { objectName: 'newEventEndTime'; colors: inspector.colors; Layout.preferredWidth: 82; text: inspector.draft.endTime||''; placeholderText: 'HH:mm'; onTextEdited: inspector.host.changeDraft('endTime',text) }
                    }
                    Text { Layout.fillWidth: true; visible: !!text; text: inspector.host.fieldErrors.endDate||inspector.host.fieldErrors.endTime||''; color: inspector.colors.error; wrapMode: Text.Wrap; font.pixelSize: 11 }
                    RowLayout {
                        visible: !inspector.host.googleDraft
                        Action { colors: inspector.colors; text: inspector.draft.important?'★ 重点':'☆ 设为重点'; selected: !!inspector.draft.important; onClicked: inspector.host.changeDraft('important',!inspector.draft.important) }
                        Action { colors: inspector.colors; visible: !!inspector.item.id; text: inspector.draft.done?'✓ 已完成':'○ 未完成'; onClicked: inspector.host.changeDraft('done',!inspector.draft.done) }
                    }
                    Action { objectName: 'expandLocation'; visible: inspector.host.googleDraft&&!inspector.host.locationExpanded; colors: inspector.colors; text: '添加地点'; onClicked: inspector.host.locationExpanded=true }
                    Field { objectName: 'newEventLocation'; visible: inspector.host.googleDraft&&inspector.host.locationExpanded; colors: inspector.colors; Layout.fillWidth: true; text: inspector.draft.location||''; placeholderText: '地点'; onTextEdited: inspector.host.changeDraft('location',text) }
                    Action { objectName: 'expandNotes'; visible: !inspector.host.notesExpanded; colors: inspector.colors; text: inspector.host.googleDraft?'添加说明':'添加笔记'; onClicked: inspector.host.notesExpanded=true }
                    ColumnLayout {
                        visible: inspector.host.notesExpanded; Layout.fillWidth: true; spacing: 6
                        Text { text: inspector.host.googleDraft?'说明':'笔记'; color: inspector.colors.muted; font.pixelSize: 11 }
                        TextArea { Layout.fillWidth: true; objectName: 'taskNotes'; text: inspector.draft.notes||''; color: inspector.colors.text; textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; selectByMouse: true; implicitHeight: Math.max(90,contentHeight+20); background: Rectangle { color: inspector.colors.raised; radius: 7 } onTextChanged: if(activeFocus)inspector.host.changeDraft('notes',text) }
                    }
                    Text { text: '子任务'; color: inspector.colors.muted; font.pixelSize: 11; visible: !!inspector.item.id&&!inspector.host.googleDraft }
                    Repeater {
                        model: inspector.host.googleDraft?[]:inspector.item.subtasks||[]
                        RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            Action { colors: inspector.colors; text: parent.modelData.done?'✓':'○'; description: parent.modelData.done?'标记子任务未完成':'完成子任务'; onClicked: inspector.host.write('update_subtask',{parent_id:inspector.item.id,subtask_id:parent.modelData.id,done:!parent.modelData.done},false,'form') }
                            Text { Layout.fillWidth: true; text: parent.modelData.title; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: inspector.colors.text; font.pixelSize: 12; font.strikeout: parent.modelData.done }
                            Action { colors: inspector.colors; text: '×'; description: '删除子任务'; onClicked: inspector.host.write('delete_subtask',{parent_id:inspector.item.id,subtask_id:parent.modelData.id},false,'form') }
                        }
                    }
                    Field { colors: inspector.colors; Layout.fillWidth: true; visible: !!inspector.item.id&&!inspector.host.googleDraft; placeholderText: '＋ 子任务 · 回车保存'; onAccepted: {if(text.trim()){inspector.host.write('add_subtask',{identity:inspector.item.id,title:text},false,'form');clear()}} }
                }
            }
        }
        Text { objectName: 'detailError'; Layout.fillWidth: true; text: inspector.host.formError; visible: !!text; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: inspector.colors.error; font.pixelSize: 11 }
        Action { objectName: 'retryOperationRead'; visible: inspector.host.operationReadFailed; colors: inspector.colors; text: '重新读取状态'; enabled: !inspector.host.reading; onClicked: inspector.host.refresh() }
        Text { visible: inspector.host.saving; text: inspector.host.googleDraft?'正在提交 Google…':'正在保存…'; color: inspector.colors.accent; font.pixelSize: 11 }
        RowLayout {
            visible: !inspector.viewingEvent; Layout.fillWidth: true
            Action { colors: inspector.colors; text: '取消'; enabled: !inspector.host.saving; onClicked: inspector.host.cancelEditing() }
            Item { Layout.fillWidth: true }
            Action { colors: inspector.colors; text: '删除'; visible: !!inspector.item.id; enabled: !inspector.host.saving&&(!inspector.host.googleDraft||!!inspector.host.googleState.eventWriteAuthorized&&!inspector.host.googleState.busy); onClicked: inspector.host.confirmDelete() }
            Action { colors: inspector.colors; objectName: 'saveTask'; text: inspector.host.saving?'提交中…':inspector.host.googleDraft?'保存到 Google':'保存'; primary: true; enabled: appCapabilities.active&&!inspector.host.saving&&(!inspector.host.googleDraft||!!inspector.host.googleState.eventWriteAuthorized&&!inspector.host.googleState.busy); onClicked: inspector.host.saveDetail() }
        }
    }
}
