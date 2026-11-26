import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import 'Calendar.js' as Cal
import '.'

Rectangle {
    id: root
    objectName: 'scheduleApplication'
    implicitWidth: 1220; implicitHeight: 780
    color: palette.background
    Palette { id: palette }
    readonly property var colors: palette
    property var snapshot: ({})
    property string selectedDate: Cal.iso(new Date())
    property string today: Cal.iso(new Date())
    property date now: new Date()
    property string viewMode: '周'
    property string section: '我的一天'
    property string query: ''
    property bool showSearch: false
    property var searchReturn: ({viewMode:'周',section:'我的一天'})
    property bool readAgain: false
    property bool showTasks: true
    property bool showDone: false
    property var hiddenCalendars: []
    property bool sidebarVisible: true
    readonly property bool narrow: width<760
    readonly property bool calendarView: !query&&viewMode!=='计划'
    readonly property bool dateNavigable: !query&&(calendarView||section==='我的一天')
    readonly property bool sideInspector: width>=1140
    readonly property var googleState: snapshot.google||({})
    property bool ready: false
    property bool reading: false
    property bool saving: false
    property bool movingOverdue: false
    property string error: ''
    property string errorKind: ''
    property string formError: ''
    property var fieldErrors: ({})
    property string googleError: ''
    property var requests: ({})
    property int serial: 0
    property var detail: null
    property var draft: ({})
    property bool dirty: false
    property bool formEditing: false
    property bool notesExpanded: false
    property bool locationExpanded: false
    property string detailOperationId: ''
    property bool operationReadFailed: false
    property var pendingDetail: null
    property string pendingAction: ''
    property bool undoNotice: false
    property string undoMessage: ''
    readonly property bool creatingGoogle: !!detail&&!detail.id&&!!draft.calendarId
    readonly property bool googleDraft: !!detail&&(!!detail.googleEvent||creatingGoogle)
    readonly property var writableCalendars: (googleState.calendars||[]).filter(function(c){return (c.accessRole==='owner'||c.accessRole==='writer')&&(googleState.selected||[]).indexOf(c.id)>=0})
    readonly property var visibleTasks: (calendarView&&!showTasks)?[]:(snapshot.tasks||[]).filter(function(t){return (showDone||!t.done)&&(!query||(t.title+' '+t.notes+' '+(t.subtasks||[]).map(function(s){return s.title}).join(' ')).toLowerCase().indexOf(query.toLowerCase())>=0)})
    readonly property var events: (googleState.events||[]).filter(function(e){return hiddenCalendars.indexOf(e.calendarId)<0}).map(function(e){return Cal.event(e)}).filter(function(e){return !query||(e.title+' '+e.description+' '+e.location).toLowerCase().indexOf(query.toLowerCase())>=0})
    readonly property var inbox: (snapshot.tasks||[]).filter(function(t){return !t.date&&!t.done})
    readonly property var overdue: (snapshot.tasks||[]).filter(function(t){return t.date&&t.date<today&&!t.done})
    readonly property var displayDays: viewMode==='日'?[selectedDate]:Cal.days(Cal.week(selectedDate),7)
    readonly property string periodTitle: Cal.periodTitle(selectedDate,viewMode)
    readonly property string contextTitle: query?'搜索结果':dateNavigable?periodTitle:section
    readonly property string compactContextTitle: dateNavigable?Cal.compactPeriodTitle(selectedDate,viewMode):contextTitle
    readonly property var sidebarScroll: sidebar.scroll

    function refresh() {
        if(!appCapabilities.active)return
        if(reading){readAgain=true;return}
        reading=true
        var id='read-'+(++serial);requests[id]={operation:'get',scope:'read'}
        appCapabilities.call('get',{},id)
    }
    function write(operation,params,closeAfter,source) {
        var scope=source||(closeAfter?'form':operation.indexOf('google_')===0?'google':'action')
        if(scope==='form'){formError='';if(closeAfter)saving=true}
        else if(scope==='google')googleError=''
        else {error='';errorKind=''}
        var id='write-'+(++serial);requests[id]={operation:operation,scope:scope,closeAfter:!!closeAfter}
        appCapabilities.call(operation,params,id)
    }
    function submitGoogle(operation,params) {
        saving=true;formError='';operationReadFailed=false
        var id='event-'+(++serial);requests[id]={operation:operation,scope:'form',eventWrite:true}
        appCapabilities.call(operation,params,id)
    }
    function closeSearch(restore) {
        query='';showSearch=false
        if(restore){viewMode=searchReturn.viewMode;section=searchReturn.section}
    }
    function openSearch() {
        if(!showSearch){searchReturn={viewMode:viewMode,section:section};showSearch=true}
        search.forceActiveFocus()
    }
    function searchFor(value) {
        if(!showSearch){searchReturn={viewMode:viewMode,section:section};showSearch=true}
        query=value
    }
    function chooseSection(value) {
        closeSearch(false);section=value;viewMode='计划'
        if(value==='我的一天')selectedDate=today
        if(narrow)sidebarDrawer.close()
    }
    function selectView(value) {closeSearch(false);viewMode=value;section='我的一天'}
    function chooseDate(day) {selectedDate=day;if(narrow)sidebarDrawer.close()}
    function showDay(day) {closeSearch(false);selectedDate=day;section='我的一天';viewMode='计划'}
    function toggleSidebar() {if(narrow)sidebarDrawer.open();else sidebarVisible=!sidebarVisible}
    function openGoogleSettings() {google.open()}
    function makeDraft(item) {
        if(!item.googleEvent)return Object.assign({},item)
        var start=new Date(item.start.dateTime),end=new Date(item.end.dateTime)
        return {title:item.title,calendarId:item.calendarId,date:Cal.iso(start),time:Cal.clock(start),endDate:Cal.iso(end),endTime:Cal.clock(end),location:item.location,notes:item.description}
    }
    function setDetail(item) {
        detail=item;draft=item.googleEvent&&item.allDay?({}):makeDraft(item)
        formEditing=!item.googleEvent;dirty=false;formError='';fieldErrors=({})
        notesExpanded=!!draft.notes;locationExpanded=!!draft.location
        if(!sideInspector)detailPopup.open()
    }
    function openItem(item) {openDetail(item)}
    function openTask(item) {openDetail(item)}
    function openDetail(item) {
        if(saving)return
        if(dirty){pendingDetail=item;pendingAction='open';discard.open();return}
        setDetail(item)
    }
    function clearDetail() {detail=null;draft=({});dirty=false;formEditing=false;formError='';fieldErrors=({});detailPopup.close()}
    function closeDetail() {
        if(saving)return
        if(dirty){pendingAction='close';discard.open();return}
        clearDetail()
    }
    function startEditing() {
        draft=makeDraft(detail);formEditing=true;dirty=false;formError='';fieldErrors=({})
        notesExpanded=!!draft.notes;locationExpanded=!!draft.location
    }
    function cancelEditing() {
        if(detail.googleEvent){if(dirty){pendingAction='view';discard.open()}else {formEditing=false;formError='';fieldErrors=({})}}
        else closeDetail()
    }
    function newTask(day,time) {openDetail({title:'',date:day,time:time||'',notes:'',important:false,done:false,subtasks:[]})}
    function chooseSaveTarget(calendarId) {
        changeDraft('calendarId',calendarId)
        if(calendarId) {
            var day=draft.date||selectedDate,clock=draft.time||'09:00'
            changeDraft('date',day);changeDraft('time',clock)
            if(!draft.endDate){var end=new Date(day+'T'+clock+':00');end.setHours(end.getHours()+1);changeDraft('endDate',Cal.iso(end));changeDraft('endTime',Cal.clock(end))}
        }
    }
    function changeDraft(key,value) {
        var next=Object.assign({},draft);next[key]=value
        if(key==='date'&&!value)next.time=''
        draft=next;dirty=true
        var errors=Object.assign({},fieldErrors);delete errors[key];fieldErrors=errors
    }
    function tomorrowDraft() {changeDraft('date',Cal.shift(today,1))}
    function saveDetail() {
        fieldErrors=({});formError=''
        var errors={}
        if(!draft.title.trim())errors.title='请输入标题'
        if((googleDraft||draft.date)&&!Cal.validDate(draft.date))errors.date='请输入有效日期 YYYY-MM-DD'
        if((googleDraft||draft.time)&&!/^([01][0-9]|2[0-3]):[0-5][0-9]$/.test(draft.time))errors.time='请输入有效时间 HH:mm'
        if(googleDraft){
            if(!Cal.validDate(draft.endDate))errors.endDate='请输入有效日期 YYYY-MM-DD'
            if(!/^([01][0-9]|2[0-3]):[0-5][0-9]$/.test(draft.endTime))errors.endTime='请输入有效时间 HH:mm'
        }
        if(Object.keys(errors).length){fieldErrors=errors;return}
        if(googleDraft) {
            var params
            try {params=Cal.eventParams(draft.title,draft.date,draft.time,draft.endDate,draft.endTime,draft.location||'',draft.notes||'')}
            catch(failure){formError=failure.message;return}
            params.calendar_id=draft.calendarId
            if(detail.id)params.event_id=detail.id
            submitGoogle(detail.id?'google_update_event':'google_create_event',params)
        } else {
            var local={title:draft.title,date:draft.date||null,time:draft.date?draft.time||'':'',notes:draft.notes,important:draft.important}
            if(detail.id){local.identity=detail.id;local.done=draft.done}
            write(detail.id?'update':'add',local,true)
        }
    }
    function checkDetailOperation() {
        var result=googleState.eventOperation
        if(!detailOperationId||!result||result.id!==detailOperationId||result.status==='running')return
        detailOperationId='';saving=false
        if(result.status==='failed'){formError=result.error;return}
        clearDetail()
    }
    function confirmDelete() {deleteConfirm.open()}
    function deleteDetail() {
        if(detail.googleEvent)submitGoogle('google_delete_event',{calendar_id:detail.calendarId,event_id:detail.id})
        else write('delete',{identity:detail.id},true)
    }
    function moveOverdueToToday() {movingOverdue=true;write('move_overdue',{target_date:today,today:today})}
    function schedule(task,day,time) {write('update',{identity:task.id,date:day,time:time||''})}
    function movePeriod(n) {if(dateNavigable)selectedDate=viewMode==='月'?Cal.changeMonth(selectedDate,n):Cal.shift(selectedDate,n*(viewMode==='周'?7:1))}
    function toggleCalendar(id) {var a=hiddenCalendars.filter(function(x){return x!==id});if(a.length===hiddenCalendars.length)a.push(id);hiddenCalendars=a}
    Keys.onPressed: function(event) {
        if(event.modifiers&Qt.ControlModifier) {
            if(event.key===Qt.Key_N){newTask(viewMode==='计划'&&section==='收集箱'?null:selectedDate,'');event.accepted=true}
            if(event.key===Qt.Key_F){openSearch();event.accepted=true}
            if(event.key===Qt.Key_Z&&snapshot.canUndo){write('undo_delete',{});event.accepted=true}
        }
    }
    Component.onCompleted: if(appCapabilities.active)refresh()
    Timer { interval: 500; repeat: true; running: !!root.detailOperationId&&!root.operationReadFailed&&appCapabilities.active; onTriggered: root.refresh() }
    Timer { interval: 15000; repeat: true; running: appCapabilities.active&&root.ready; onTriggered: root.refresh() }
    Timer { interval: 30000; repeat: true; running: appCapabilities.active; onTriggered: root.now=new Date() }
    Connections {
        target: appCapabilities
        function onChanged() {
            if(appCapabilities.active)root.refresh()
            else {root.reading=false;root.ready=false;root.snapshot=({});root.readAgain=false}
        }
        function onCompleted(id,resultJson) {
            var request=root.requests[id];if(!request)return;delete root.requests[id]
            if(request.operation==='get') {
                if(!appCapabilities.active){root.reading=false;return}
                if(root.operationReadFailed){root.operationReadFailed=false;root.formError=''}
                var data=JSON.parse(resultJson),follow=root.selectedDate===root.today
                root.snapshot=data;root.today=data.timeContext.date;root.now=new Date(data.timeContext.now)
                if(follow)root.selectedDate=root.today
                root.reading=false;root.ready=true
                if(root.errorKind==='read'){root.error='';root.errorKind=''}
                if(root.detail&&root.detail.id&&!root.saving) {
                    var current=root.detail.googleEvent?(data.google.events||[]).filter(function(e){return e.id===root.detail.id&&e.calendarId===root.detail.calendarId})[0]:data.tasks.filter(function(t){return t.id===root.detail.id})[0]
                    if(current){root.detail=current.googleEvent?Cal.event(current):current;if(!root.dirty&&(!root.detail.googleEvent||!root.detail.allDay))root.draft=root.makeDraft(root.detail)}
                }
                root.checkDetailOperation()
                if(root.readAgain){root.readAgain=false;root.refresh()}
            } else {
                if(request.operation==='move_overdue')root.movingOverdue=false
                if(request.eventWrite)root.detailOperationId=JSON.parse(resultJson).operationId
                if(request.closeAfter){root.saving=false;root.clearDetail()}
                if(request.operation==='delete'||request.operation==='delete_subtask'){root.undoNotice=true;root.undoMessage=request.operation==='delete'?'已删除任务':'已删除子任务'}
                if(request.operation==='undo_delete')root.undoNotice=false
                root.refresh()
            }
        }
        function onFailed(id,message) {
            var request=root.requests[id];if(!request)return;delete root.requests[id]
            if(request.operation==='move_overdue')root.movingOverdue=false
            if(request.operation==='get'&&root.detailOperationId){
                root.reading=false;root.readAgain=false;root.operationReadFailed=true;root.formError='读取提交结果失败：'+message
                return
            }
            if(request.scope==='form'){root.formError=message;root.saving=false}
            else if(request.scope==='google')root.googleError=message
            else {root.error=message;root.errorKind=request.scope==='read'?'read':'action'}
            if(request.operation==='get'){root.reading=false;root.ready=false;root.readAgain=false}
        }
    }

    ColumnLayout {
        anchors.fill: parent; spacing: 0
        Rectangle {
            objectName: 'scheduleAppHeader'
            Layout.fillWidth: true; Layout.preferredHeight: (root.narrow?102:62)+(root.showSearch?44:0); color: palette.surface
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 10; spacing: 4
                RowLayout {
                    Layout.fillWidth: true; spacing: 4
                    Action { objectName: 'toggleSidebar'; colors: root.colors; text: '☰'; description: '展开或收起侧栏'; onClicked: root.toggleSidebar() }
                    Text { visible: !root.narrow; text: '日程'; color: palette.text; font.pixelSize: 19; font.weight: Font.DemiBold }
                    Loader { visible: !root.narrow&&root.dateNavigable; active: visible; sourceComponent: dateNavigation }
                    Text { Layout.fillWidth: true; Layout.minimumWidth: 0; text: root.narrow?root.compactContextTitle:root.contextTitle; color: palette.text; font.pixelSize: root.narrow?12:14; font.weight: Font.Medium; elide: Text.ElideRight; HoverHandler { id: periodHover } ToolTip.visible: periodHover.hovered; ToolTip.text: root.contextTitle }
                    Loader { visible: !root.narrow; active: visible; sourceComponent: viewSelector }
                    Action { colors: root.colors; text: '⌕'; description: '搜索日程'; selected: root.showSearch; onClicked: {if(root.showSearch)root.closeSearch(true);else root.openSearch()} }
                    Action { colors: root.colors; objectName: 'createTask'; text: '＋ 新建'; primary: true; enabled: appCapabilities.active&&!root.saving; onClicked: root.newTask(root.viewMode==='计划'&&root.section==='收集箱'?null:root.selectedDate,'') }
                    Action { id: moreButton; objectName: 'moreOperations'; colors: root.colors; text: '⋯'; description: root.googleState.error&&(!root.calendarView||root.narrow||!root.sidebarVisible)?'更多操作：日历存在错误':'更多操作'; onClicked: more.open(); Rectangle { visible: !!root.googleState.error&&(!root.calendarView||root.narrow||!root.sidebarVisible); anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 5; width: 5; height: 5; radius: 3; color: root.colors.error } }
                }
                RowLayout {
                    visible: root.narrow; Layout.fillWidth: true
                    Loader { visible: root.dateNavigable; active: visible; sourceComponent: dateNavigation }
                    Item { Layout.fillWidth: true }
                    Loader { active: visible; sourceComponent: viewSelector }
                }
                RowLayout {
                    visible: root.showSearch; Layout.fillWidth: true
                    Field { id: search; colors: root.colors; objectName: 'scheduleAppSearch'; Layout.fillWidth: true; text: root.query; placeholderText: '搜索任务和日历'; onTextEdited: root.searchFor(text) }
                    Action { colors: root.colors; text: '取消'; onClicked: root.closeSearch(true) }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: palette.line }
        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 0
            Item { id: sidebarSlot; visible: !root.narrow&&root.sidebarVisible; Layout.preferredWidth: 214; Layout.fillHeight: true }
            Rectangle { visible: sidebarSlot.visible; width: 1; Layout.fillHeight: true; color: palette.line }
            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumWidth: 0; spacing: 0
                Rectangle {
                    Layout.fillWidth: true; implicitHeight: notice.implicitHeight+18
                    visible: root.ready&&(!!root.error||!!root.snapshot.storageNotice); color: palette.surface
                    RowLayout { anchors.fill: parent; anchors.margins: 8
                        Text { id: notice; Layout.fillWidth: true; text: root.error||root.snapshot.storageNotice||''; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: palette.error; font.pixelSize: 11 }
                        Action { visible: !!root.error; colors: root.colors; text: '关闭'; onClicked: root.error='' }
                    }
                }
                Loader {
                    id: content; Layout.fillWidth: true; Layout.fillHeight: true
                    sourceComponent: !root.ready?loadState:root.query||root.viewMode==='计划'?agenda:root.viewMode==='月'?month:timegrid
                    Component { id: timegrid; TimeGrid { host: root; days: root.displayDays } }
                    Component { id: month; MonthView { host: root } }
                    Component { id: agenda; Rectangle { color: root.colors.background; Agenda { host: root; anchors.fill: parent; anchors.margins: root.narrow?12:25 } } }
                    Component {
                        id: loadState
                        Item { Column { anchors.centerIn: parent; width: Math.max(0,Math.min(parent.width-30,440)); spacing: 14
                            Text { width: parent.width; text: !appCapabilities.active?'请先连接日程组件':root.reading?'正在读取日程…':root.errorKind==='read'?'日程读取失败':'读取日程'; color: root.colors.text; font.pixelSize: 21; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
                            Text { objectName: 'readStateMessage'; width: parent.width; visible: !appCapabilities.active||root.errorKind==='read'; text: !appCapabilities.active?'请在应用的“组件连接 / 权限”中完成连接。':root.error; textFormat: Text.PlainText; color: root.colors.muted; wrapMode: Text.Wrap; font.pixelSize: 12; horizontalAlignment: Text.AlignHCenter }
                            Action { objectName: 'retryRead'; anchors.horizontalCenter: parent.horizontalCenter; colors: root.colors; visible: appCapabilities.active&&!root.reading; text: root.errorKind==='read'?'重新读取':'读取日程'; primary: true; onClicked: root.refresh() }
                        } }
                    }
                }
            }
            Rectangle { visible: root.sideInspector&&!!root.detail; width: 1; Layout.fillHeight: true; color: palette.line }
            Loader { Layout.preferredWidth: 340; Layout.fillHeight: true; visible: root.sideInspector&&!!root.detail; active: visible; sourceComponent: inspectorComponent }
        }
    }
    Component { id: dateNavigation; RowLayout {
        spacing: 2
        Action { colors: root.colors; text: '今天'; onClicked: root.selectedDate=root.today }
        Action { colors: root.colors; text: '‹'; description: '上一个日期范围'; onClicked: root.movePeriod(-1) }
        Action { colors: root.colors; text: '›'; description: '下一个日期范围'; onClicked: root.movePeriod(1) }
    } }
    Component { id: viewSelector; RowLayout {
        spacing: 2
        RowLayout { visible: root.width>=1100
            Repeater { model: ['日','周','月','计划']; Action { required property string modelData; colors: root.colors; objectName: 'view_'+modelData; text: modelData==='计划'?'每日计划':modelData; selected: root.viewMode===modelData&&!root.query; onClicked: root.selectView(modelData) } }
        }
        ComboBox { id: selector; objectName: 'scheduleAppCompactView'; visible: root.width<1100; implicitWidth: 104; implicitHeight: 34
            model: ['日','周','月','每日计划']; currentIndex: ['日','周','月','计划'].indexOf(root.viewMode)
            onActivated: function(index) {root.selectView(['日','周','月','计划'][index])}
            contentItem: Text { leftPadding: 10; rightPadding: 22; text: selector.displayText; color: root.colors.text; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
            palette.window: root.colors.surface; palette.windowText: root.colors.text
            palette.button: root.colors.raised; palette.buttonText: root.colors.text
            palette.base: root.colors.surface; palette.text: root.colors.text
            palette.mid: root.colors.hover; palette.dark: root.colors.muted
            palette.light: root.colors.selected; palette.midlight: root.colors.hover
            palette.highlight: root.colors.accent; palette.highlightedText: root.colors.text
            background: Rectangle { color: root.colors.raised; radius: 7 }
        }
    } }
    component MenuOption: MenuItem {
        id: option
        implicitWidth: 200; implicitHeight: 36
        contentItem: Text { text: option.text; textFormat: Text.PlainText; leftPadding: 30; rightPadding: 10; color: option.enabled?root.colors.text:root.colors.muted; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
        indicator: Text { x: 10; anchors.verticalCenter: parent.verticalCenter; visible: option.checkable&&option.checked; text: '✓'; color: root.colors.accent; font.pixelSize: 12 }
        background: Rectangle { radius: 5; color: option.highlighted?root.colors.hover:'transparent'; border.width: option.visualFocus?1:0; border.color: root.colors.accent }
    }
    Menu {
        id: more; parent: moreButton; y: moreButton.height; width: 200
        x: Math.min(0,root.width-moreButton.mapToItem(root,0,0).x-width-8)
        font.pixelSize: 12
        palette.window: root.colors.surface; palette.text: root.colors.text; palette.buttonText: root.colors.text
        palette.highlight: root.colors.selected; palette.highlightedText: root.colors.text
        background: Rectangle { color: root.colors.surface; radius: 8; border.color: root.colors.line }
        MenuOption { id: completedFilter; objectName: 'showCompleted'; text: '显示已完成任务'; visible: !!root.query||root.calendarView||root.section==='我的一天'; height: visible?implicitHeight:0; checkable: true; checked: root.showDone; onTriggered: root.showDone=!root.showDone }
        MenuOption { text: '刷新'; enabled: appCapabilities.active&&!root.reading; onTriggered: {root.refresh();if(root.googleState.connected&&!root.googleState.busy)root.write('google_sync',{})} }
        MenuOption { text: root.googleState.error?'日历设置 · 有错误':'日历设置'; visible: !root.calendarView||root.narrow||!root.sidebarVisible; height: visible?implicitHeight:0; onTriggered: root.openGoogleSettings() }
        MenuOption { text: root.colors.dark?'使用浅色外观':'使用深色外观'; onTriggered: root.colors.dark=!root.colors.dark }
        MenuOption { text: '撤销删除'; enabled: !!root.snapshot.canUndo; onTriggered: root.write('undo_delete',{}) }
    }
    Drawer { id: sidebarDrawer; objectName: 'sidebarDrawer'; width: Math.min(280,root.width-40); height: root.height; edge: Qt.LeftEdge; dragMargin: 0; background: Rectangle { color: root.colors.sidebar } }
    Sidebar { id: sidebar; host: root; parent: root.narrow?sidebarDrawer.contentItem:sidebarSlot; width: parent.width; height: parent.height }
    onNarrowChanged: if(!narrow)sidebarDrawer.close()
    Rectangle {
        objectName: 'undoFeedback'; visible: root.undoNotice&&!!root.snapshot.canUndo
        anchors.bottom: parent.bottom; anchors.bottomMargin: 14; anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(root.width-24,350); height: 48; radius: 9; color: palette.raised; border.color: palette.line
        RowLayout { anchors.fill: parent; anchors.margins: 8
            Text { Layout.fillWidth: true; text: root.undoMessage; color: palette.text; font.pixelSize: 12 }
            Action { colors: root.colors; text: '撤销'; onClicked: root.write('undo_delete',{}) }
            Action { colors: root.colors; text: '×'; description: '关闭删除提示'; onClicked: root.undoNotice=false }
        }
    }
    Component { id: inspectorComponent; Inspector { host: root } }
    Popup {
        id: detailPopup; parent: Overlay.overlay; anchors.centerIn: parent
        width: Math.min(390,root.width-20); height: root.height-20; padding: 0; modal: true; closePolicy: Popup.NoAutoClose
        background: Rectangle { color: root.colors.surface; radius: 12; border.color: root.colors.line }
        Loader { anchors.fill: parent; active: !!root.detail&&!root.sideInspector; sourceComponent: inspectorComponent }
    }
    onSideInspectorChanged: {if(detail){if(sideInspector)detailPopup.close();else detailPopup.open()}}
    Dialog {
        id: discard; parent: Overlay.overlay; anchors.centerIn: parent; title: '放弃未保存的修改？'; modal: true
        standardButtons: Dialog.Discard|Dialog.Cancel
        background: Rectangle { color: root.colors.surface; radius: 10; border.color: root.colors.line }
        palette.window: root.colors.surface; palette.windowText: root.colors.text; palette.text: root.colors.text
        palette.buttonText: root.colors.text; palette.button: root.colors.raised; palette.mid: root.colors.hover
        palette.dark: root.colors.accent; palette.brightText: root.colors.onAccent
        palette.highlight: root.colors.accent; palette.highlightedText: root.colors.onAccent
        onDiscarded: {
            root.dirty=false
            if(root.pendingAction==='open')root.setDetail(root.pendingDetail)
            else if(root.pendingAction==='view'){root.formEditing=false;root.formError='';root.fieldErrors=({})}
            else root.clearDetail()
            root.pendingDetail=null;root.pendingAction=''
        }
    }
    Dialog {
        id: deleteConfirm; parent: Overlay.overlay; anchors.centerIn: parent
        title: root.detail&&root.detail.googleEvent?'从 Google 删除此事件？':'删除此任务？'; modal: true
        standardButtons: Dialog.Yes|Dialog.No
        background: Rectangle { color: root.colors.surface; radius: 10; border.color: root.colors.line }
        palette.window: root.colors.surface; palette.windowText: root.colors.text; palette.text: root.colors.text
        palette.buttonText: root.colors.text; palette.button: root.colors.raised; palette.mid: root.colors.hover
        palette.dark: root.colors.accent; palette.brightText: root.colors.onAccent
        palette.highlight: root.colors.accent; palette.highlightedText: root.colors.onAccent
        onAccepted: root.deleteDetail()
    }
    GoogleSettings { id: google; host: root }
}
