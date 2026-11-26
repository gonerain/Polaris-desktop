import json
from pathlib import Path
import tempfile
import unittest

try:
    from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl, QTimer, QEventLoop, Qt, QEvent, QPointF, qInstallMessageHandler
    from PySide6.QtGui import QGuiApplication, QMouseEvent, QColor, QKeyEvent
    from PySide6.QtQuick import QQuickView
    from PySide6.QtQml import QQmlExpression, QQmlEngine
    from shiboken6 import delete
except ImportError:
    QGuiApplication = None

from polaris_schedule import Schedule

PACKAGE = Path(__file__).resolve().parents[1]


def wait(ms=20):
    loop=QEventLoop(); QTimer.singleShot(ms,loop.quit); loop.exec()


if QGuiApplication:
    class Bridge(QObject):
        changed=Signal()
        completed=Signal(str,str)
        failed=Signal(str,str)
        def __init__(self,schedule):
            super().__init__(); self.schedule=schedule; self.enabled=True; self.calls=[]; self.fail_write=False; self.fail_read=False
        @Property(bool,notify=changed)
        def active(self): return self.enabled
        @Slot(str,'QVariantMap',str)
        def call(self,alias,params,request):
            self.calls.append((alias,dict(params)))
            def finish():
                try:
                    if alias=='get':
                        if self.fail_read: raise ValueError('读取失败')
                        value=self.schedule.get()
                    elif self.fail_write: raise ValueError('保存失败，请保留输入')
                    elif alias in ('google_create_event','google_update_event','google_delete_event'):
                        value={'accepted':True,'operationId':request}
                        self.schedule.google.event_operation={'id':request,'status':'running','error':''}
                    elif alias.startswith('google_'): value={'accepted':True}
                    else: value=getattr(self.schedule.store,alias)(**params)
                    self.completed.emit(request,json.dumps(value,ensure_ascii=False))
                except Exception as error: self.failed.emit(request,str(error))
            QTimer.singleShot(0,self,finish)


@unittest.skipIf(QGuiApplication is None,'PySide6 required')
class ApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app=QGuiApplication.instance() or QGuiApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.schedule=Schedule(self.tmp.name)
        self.schedule.store.add('Inbox task')
        self.schedule.store.add('Timed task',date='2026-11-17',time='10:00',notes='Notes')
        self.schedule.google.data.update(connected=True,eventWriteAuthorized=True,selected=['g'],calendars=[{'id':'g','title':'Work','color':'#5298e9','primary':True,'accessRole':'owner'}],cache={'g':{'events':{
            'e':{'id':'e','summary':'Design review','start':{'dateTime':'2026-11-17T09:00:00+08:00'},'end':{'dateTime':'2026-11-17T10:30:00+08:00'},'htmlLink':'https://www.google.com/calendar/event?eid=test'},
            'e2':{'id':'e2','summary':'Overlapping meeting','start':{'dateTime':'2026-11-17T09:30:00+08:00'},'end':{'dateTime':'2026-11-17T11:00:00+08:00'}},
            'a':{'id':'a','summary':'All-day trip','start':{'date':'2026-11-17'},'end':{'date':'2026-11-19'}}
        }}},lastSync='2026-11-17T10:00:00+08:00')
        self.messages=[];self.old=qInstallMessageHandler(lambda kind,ctx,message:self.messages.append(message))
        self.bridge=Bridge(self.schedule);self.view=QQuickView();self.view.setResizeMode(QQuickView.SizeRootObjectToView)
        self.view.engine().rootContext().setContextProperty('appCapabilities',self.bridge)
        self.view.setSource(QUrl.fromLocalFile(str(PACKAGE/'Main.qml')))
        self.assertEqual(self.view.status(),QQuickView.Ready,'\n'.join(self.messages))
        self.root=self.view.rootObject();self.view.resize(1280,800);self.view.show();wait()
        self.root.setProperty('selectedDate','2026-11-17')
    def tearDown(self):
        self.view.close();delete(self.view);delete(self.bridge);self.app.processEvents();qInstallMessageHandler(self.old)
        self.schedule.google.stop();self.tmp.cleanup()
        errors=[m for m in self.messages if any(k in m for k in ('ReferenceError','TypeError','Unable to assign','Binding loop','not a type','Cannot assign','is not defined'))]
        self.assertEqual(errors,[])
    def js(self,code):
        exp=QQmlExpression(QQmlEngine.contextForObject(self.root),self.root,code);value,_=exp.evaluate()
        self.assertFalse(exp.hasError(),exp.error().toString());return value
    def js_object(self,item,code):
        expression=QQmlExpression(QQmlEngine.contextForObject(item),item,code)
        value,_=expression.evaluate()
        self.assertFalse(expression.hasError(),expression.error().toString())
        return value

    def assert_text_contrast(self,foreground,background,state):
        def luminance(value):
            color=QColor(value);self.assertTrue(color.isValid(),value)
            channels=[color.redF(),color.greenF(),color.blueF()]
            channels=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in channels]
            return sum(c*w for c,w in zip(channels,(.2126,.7152,.0722)))
        a,b=luminance(foreground),luminance(background)
        ratio=(max(a,b)+.05)/(min(a,b)+.05)
        self.assertGreaterEqual(ratio,4.5,state+': '+foreground+' on '+background+' contrast='+str(ratio))

    def test_dropdown_text_contrast_in_both_themes_and_all_expanded_states(self):
        self.view.resize(640,700);wait()
        for dark in (True,False):
            self.js('colors.dark='+str(dark).lower())
            self.js("newTask('2026-11-17','09:00')");wait()
            destination=self.root.findChild(QObject,'saveDestination')
            self.check_dropdown_contrast(destination,'destination dark='+str(dark))
            self.js('clearDetail()');wait()
            selector=self.root.findChild(QObject,'scheduleAppCompactView')
            self.check_dropdown_contrast(selector,'view selector dark='+str(dark))

    def check_dropdown_contrast(self,combo,label):
        def check(foreground,background,state):
            self.assert_text_contrast(self.js_object(combo,foreground),self.js_object(combo,background),label+' '+state)
        check('contentItem.color.toString()','background.color.toString()','closed')
        self.js_object(combo,'forceActiveFocus();popup.open()');wait(100)
        check('contentItem.color.toString()','background.color.toString()','expanded button')
        self.dropdown_key(Qt.Key_Home)
        self.assertEqual(self.js_object(combo,'highlightedIndex'),0)
        check('popup.contentItem.itemAtIndex(1).contentItem.color.toString()','popup.background.color.toString()','unselected option')
        self.dropdown_key(Qt.Key_Down)
        self.assertEqual(self.js_object(combo,'highlightedIndex'),1)
        check('popup.contentItem.itemAtIndex(1).contentItem.color.toString()','popup.contentItem.itemAtIndex(1).background.color.toString()','highlighted option')
        self.js_object(combo,'popup.contentItem.itemAtIndex(1).down=true');wait()
        check('popup.contentItem.itemAtIndex(1).contentItem.color.toString()','popup.contentItem.itemAtIndex(1).background.color.toString()','pressed option')
        self.js_object(combo,'popup.contentItem.itemAtIndex(1).down=false')
        self.view.grabWindow().save('/tmp/polaris-contrast-after-'+('dark' if self.js('colors.dark') else 'light')+'-'+('destination' if combo.objectName()=='saveDestination' else 'view')+'.png')
        self.js_object(combo,'popup.close()');wait()

    def dropdown_key(self,key):
        QGuiApplication.sendEvent(self.view,QKeyEvent(QEvent.KeyPress,key,Qt.NoModifier))
        QGuiApplication.sendEvent(self.view,QKeyEvent(QEvent.KeyRelease,key,Qt.NoModifier))
        wait()

    def test_confirmation_header_footer_and_button_contrast_in_both_themes(self):
        self.js('openItem(events[0])');wait()
        for dark in (True,False):
            self.js('colors.dark='+str(dark).lower())
            for dialog,buttons in (('deleteConfirm',('Yes','No')),('discard',('Discard','Cancel'))):
                self.js(dialog+'.open()');wait(100)
                self.assert_text_contrast(self.js(dialog+'.header.color.toString()'),self.js(dialog+'.header.background.color.toString()'),dialog+' header dark='+str(dark))
                self.assertEqual(self.js(dialog+'.footer.background.color.toString()'),self.js('colors.surface.toString()'))
                for button in buttons:
                    control=dialog+'.standardButton(Dialog.'+button+')'
                    self.assert_text_contrast(self.js(control+'.contentItem.color.toString()'),self.js(control+'.background.color.toString()'),dialog+' '+button+' dark='+str(dark))
                    self.js(control+'.down=true');wait()
                    self.assert_text_contrast(self.js(control+'.contentItem.color.toString()'),self.js(control+'.background.color.toString()'),dialog+' pressed '+button+' dark='+str(dark))
                    self.js(control+'.down=false')
                self.view.grabWindow().save('/tmp/polaris-contrast-after-'+('dark' if dark else 'light')+'-'+dialog+'.png')
                self.js(dialog+'.close()');wait()

    def test_views_resize_and_render(self):
        self.assertTrue(self.root.property('ready'))
        for mode in ['周','日','月','计划']:
            self.root.setProperty('viewMode',mode);wait()
        self.view.resize(640,600);self.root.setProperty('viewMode','周');wait()
        self.view.resize(1280,800);self.root.setProperty('viewMode','周');wait()
        self.view.grabWindow().save('/tmp/polaris-schedule-app.png')
    def test_create_edit_delete_and_undo(self):
        self.js("newTask('2026-11-17','13:30')");self.js("changeDraft('title','New task')");self.js('saveDetail()');wait()
        task=next(t for t in self.schedule.store.tasks() if t['title']=='New task');self.assertEqual(task['time'],'13:30')
        self.js("openTask(snapshot.tasks.filter(function(t){return t.id==='"+task['id']+"'})[0])");self.js("changeDraft('notes','Edited')");self.js('saveDetail()');wait()
        self.assertEqual(self.schedule.store.get(task['id'])['notes'],'Edited')
        self.js("write('delete',{identity:'"+task['id']+"'},true)");wait();self.assertTrue(self.schedule.store.can_undo)
        self.js("write('undo_delete',{})");wait();self.assertEqual(self.schedule.store.get(task['id'])['notes'],'Edited')
    def test_unsaved_draft_and_failed_write(self):
        self.js("newTask(null,'')");self.js("changeDraft('title','Keep my input')");self.bridge.fail_write=True
        self.js('saveDetail()');wait();self.assertEqual(self.js('draft.title'),'Keep my input');self.assertTrue(self.js('dirty'));self.assertFalse(self.js('saving'))
        self.js('closeDetail()');self.assertIsNotNone(self.js('detail'));self.assertTrue(self.js('discard.visible'))
    def test_schedule_task_and_subtasks(self):
        task=self.schedule.store.tasks()[0]
        self.js("schedule(snapshot.tasks[0],'2026-11-18','08:30')");wait()
        self.assertEqual(self.schedule.store.get(task['id'])['time'],'08:30')
        self.js("write('add_subtask',{identity:'"+task['id']+"',title:'Step'})");wait()
        self.assertEqual(self.schedule.store.get(task['id'])['subtasks'][0]['title'],'Step')
    def test_calendar_visibility_search_and_details(self):
        self.assertEqual(self.js('events.length'),3)
        self.js("toggleCalendar('g')");self.assertEqual(self.js('events.length'),0)
        self.js("toggleCalendar('g')");self.root.setProperty('query','Design');self.assertEqual(self.js('events.length'),1)
        self.js('openItem(events[0])');self.assertTrue(self.js('detail.googleEvent'))
        self.assertIn('09:00',self.js('detail.detailTime'))
    def test_calendar_math_overlap_and_exclusive_end(self):
        self.assertEqual(self.js("Cal.shift('2024-02-28',1)"),'2024-02-29')
        self.assertEqual(self.js("Cal.changeMonth('2024-01-31',1)"),'2024-02-29')
        self.assertEqual(self.js("Cal.timed(events,[],'2026-11-17')[0].columns"),2)
        self.assertFalse(self.js("Cal.onDay(events.filter(function(e){return e.id==='a'})[0],'2026-11-19')"))
    def test_inactive_view_clears_snapshot(self):
        self.bridge.enabled=False;self.bridge.changed.emit();wait()
        self.assertEqual(self.js('(snapshot.tasks||[]).length'),0)
        self.assertFalse(self.root.property('ready'))
    def test_google_settings_and_narrow_inspector(self):
        self.js('google.open()');wait();self.js('google.close()')
        self.view.resize(640,600);wait();self.js('openItem(events[0])');wait()
        self.assertTrue(self.js('detailPopup.visible'))
    def test_header_actions_fit_and_filters_are_in_menu(self):
        for width in (360,640,760,980,1144,1280):
            self.view.resize(width,600);wait()
            header=self.root.findChild(QObject,'scheduleAppHeader')
            button=self.root.findChild(QObject,'createTask')
            self.assertEqual(header.height(),102 if width<760 else 62)
            self.assertGreaterEqual(button.mapToScene(QPointF()).x(),0)
            self.assertLessEqual(button.mapToScene(QPointF(button.width(),0)).x(),width)
            self.assertEqual(button.property('text'),'＋ 新建')
            more=self.root.findChild(QObject,'moreOperations')
            self.assertLessEqual(more.mapToScene(QPointF(more.width(),0)).x(),width)
            self.assertFalse(self.js('more.visible'))
        self.view.resize(360,600);wait();self.view.grabWindow().save('/tmp/polaris-schedule-app-compact.png')
    def test_drag_inbox_to_time_grid(self):
        task=next(t for t in self.schedule.store.tasks() if not t['date'])
        self.js('sidebarScroll.contentItem.contentY=Math.max(0,sidebarScroll.contentItem.contentHeight-sidebarScroll.height)');wait()
        def visual(item,name):
            if item.objectName()==name:return item
            for child in item.childItems():
                found=visual(child,name)
                if found is not None:return found
        grip=visual(self.root,'taskGrip_'+task['id']);target=visual(self.root,'timeDay_2026-11-18')
        start=grip.mapToScene(QPointF(grip.width()/2,grip.height()/2));end=target.mapToScene(QPointF(target.width()/2,9*64+32))
        def send(kind,point,button,buttons):QGuiApplication.sendEvent(self.view,QMouseEvent(kind,point,point,button,buttons,Qt.NoModifier))
        send(QEvent.MouseButtonPress,start,Qt.LeftButton,Qt.LeftButton)
        for step in range(1,21):
            p=start+(end-start)*(step/20);send(QEvent.MouseMove,p,Qt.NoButton,Qt.LeftButton);wait(2)
        send(QEvent.MouseButtonRelease,end,Qt.LeftButton,Qt.NoButton);wait()
        updated=self.schedule.store.get(task['id']);self.assertEqual(updated['date'],'2026-11-18');self.assertEqual(updated['time'],'09:30')
    def test_new_form_explicit_google_destination_and_remote_result(self):
        before=self.schedule.store.tasks()
        self.js("newTask('2026-11-17','23:30');changeDraft('title','Google meeting');changeDraft('notes','Keep notes');chooseSaveTarget('g')")
        self.assertTrue(self.js('creatingGoogle'))
        self.assertEqual(self.js('draft.endDate'),'2026-11-18')
        self.assertEqual(self.js('draft.endTime'),'00:30')
        self.assertEqual(self.js('draft.notes'),'Keep notes')
        self.assertEqual(self.root.findChild(QObject,'saveTask').property('text'),'保存到 Google')
        self.js('saveDetail()');wait()
        alias,params=next((a,p) for a,p in self.bridge.calls if a=='google_create_event')
        self.assertEqual(params['calendar_id'],'g')
        self.assertEqual(params['start'],'2026-11-17T15:30:00.000Z')
        self.assertEqual(params['end'],'2026-11-17T16:30:00.000Z')
        self.assertEqual(params['description'],'Keep notes')
        self.assertTrue(self.js('saving'))
        self.assertIsNotNone(self.js('detail'))
        self.assertEqual(self.schedule.store.tasks(),before)
        self.schedule.google.event_operation={'id':self.js('detailOperationId'),'status':'succeeded','error':''}
        self.js('refresh()');wait()
        self.assertFalse(self.js('saving'));self.assertIsNone(self.js('detail'))

    def test_destination_switch_retains_draft_and_local_is_default(self):
        self.js("newTask(null,'');changeDraft('title','Local title');chooseSaveTarget('g');changeDraft('location','Office');chooseSaveTarget('')")
        self.assertFalse(self.js('creatingGoogle'))
        self.assertEqual(self.js('draft.title'),'Local title')
        self.js('saveDetail()');wait()
        self.assertTrue(any(t['title']=='Local title' for t in self.schedule.store.tasks()))
        self.assertFalse(any(a=='google_create_event' for a,p in self.bridge.calls))
        self.js("newTask('2026-11-17','09:30')")
        self.assertFalse(self.js('creatingGoogle'))

    def test_new_google_form_failure_preserves_destination_and_values(self):
        self.js("newTask('2026-11-17','09:30');changeDraft('title','Retain');chooseSaveTarget('g');saveDetail()")
        wait()
        self.schedule.google.event_operation={'id':self.js('detailOperationId'),'status':'failed','error':'Remote failed'}
        self.js('refresh()');wait()
        self.assertFalse(self.js('saving'));self.assertTrue(self.js('dirty'))
        self.assertEqual(self.js('draft.calendarId'),'g');self.assertEqual(self.js('draft.title'),'Retain')
        self.assertEqual(self.js('formError'),'Remote failed')
        self.assertEqual(self.js('error'),'')
        self.bridge.fail_write=True;self.js('saveDetail()');wait()
        self.assertFalse(self.js('saving'));self.assertEqual(self.js('draft.title'),'Retain')
        self.view.grabWindow().save('/tmp/polaris-save-to-google.png')

    def test_existing_local_task_cannot_change_destination(self):
        self.js('openTask(snapshot.tasks[0])');wait()
        self.assertFalse(self.root.findChild(QObject,'saveDestination').isVisible())
        self.assertFalse(self.js('creatingGoogle'))

    def test_no_duplicate_google_creation_or_editor(self):
        self.assertIsNone(self.root.findChild(QObject,'createGoogleEvent'))
        self.assertIsNone(self.root.findChild(QObject,'eventEditor'))
        self.assertFalse((PACKAGE/'EventEditor.qml').exists())

    def test_google_edit_failed_result_retains_input_and_delete(self):
        self.js('openItem(events[0]);startEditing()');wait()
        self.js("changeDraft('title','Keep input');saveDetail()");wait()
        self.assertTrue(any(alias=='google_update_event' for alias,params in self.bridge.calls))
        self.schedule.google.event_operation={'id':self.js('detailOperationId'),'status':'failed','error':'Google rejected write'}
        self.js('refresh()');wait()
        self.assertTrue(self.js('formEditing'));self.assertFalse(self.js('saving'))
        self.assertEqual(self.js('draft.title'),'Keep input');self.assertEqual(self.js('formError'),'Google rejected write')
        self.assertEqual(self.js('error'),'')
        self.js('deleteDetail()');wait()
        self.assertTrue(any(alias=='google_delete_event' and params['event_id']=='e' for alias,params in self.bridge.calls))
        self.schedule.google.event_operation={'id':self.js('detailOperationId'),'status':'succeeded','error':''}
        self.js('refresh()');wait()
        self.assertIsNone(self.js('detail'))

    def test_google_invalid_input_and_immediate_failure(self):
        self.view.resize(640,600);wait();self.js("newTask('2026-11-17','09:00');chooseSaveTarget('g');changeDraft('title','Meeting');changeDraft('endTime','09:00');saveDetail()")
        self.assertIn('结束时间',self.js('formError'));self.assertFalse(self.js('saving'))
        self.bridge.fail_write=True
        self.js("changeDraft('endTime','11:00');saveDetail()");wait()
        self.assertIn('保存失败',self.js('formError'));self.assertFalse(self.js('saving'))
        self.assertEqual(self.js('draft.title'),'Meeting')
        self.view.grabWindow().save('/tmp/polaris-google-event-editor.png')

    def test_google_readonly_and_recurring_edit_restrictions(self):
        self.schedule.google.data['cache']['g']['events']['e']['recurringEventId']='series'
        self.schedule.google.data['eventWriteAuthorized']=False
        self.js('refresh()');wait()
        self.assertFalse(self.js('events[0].editable'))
        self.js('openItem(events[0])');wait()
        self.assertFalse(self.root.findChild(QObject,'editGoogleEvent').isVisible())
        self.js("closeDetail();newTask('2026-11-17','09:00');chooseSaveTarget('g')");wait()
        self.assertFalse(self.root.findChild(QObject,'saveTask').isEnabled())
        self.js('google.open()');wait();self.js('google.close()')

    def test_search_state_follows_navigation_and_cancel_restores_view(self):
        self.js("selectView('月');openSearch();searchFor('Design')");wait()
        self.assertEqual(self.js('search.text'),'Design')
        self.assertFalse(self.js('dateNavigable'))
        self.js('closeSearch(true)');wait()
        self.assertEqual(self.js('viewMode'),'月');self.assertEqual(self.js('search.text'),'')
        self.js("searchFor('Design');chooseSection('收集箱')");wait()
        self.assertEqual(self.js('query'),'');self.assertEqual(self.js('search.text'),'')
        self.assertFalse(self.js('showSearch'))
        self.view.resize(360,600);self.js("searchFor('Inbox')");wait()
        self.assertEqual(self.js('search.text'),'Inbox')
        button=self.root.findChild(QObject,'createTask')
        self.assertLessEqual(button.mapToScene(QPointF(button.width(),0)).x(),360)

    def test_non_date_sections_have_no_ineffective_date_navigation(self):
        for section in ('收集箱','待重新安排','已完成'):
            self.js("chooseSection('"+section+"')")
            before=self.js('selectedDate');self.js('movePeriod(1)')
            self.assertEqual(self.js('selectedDate'),before)
            self.assertEqual(self.js('contextTitle'),section)
            self.assertFalse(self.js('dateNavigable'))
        self.js("chooseSection('我的一天')")
        before=self.js('selectedDate');self.js('movePeriod(1)')
        self.assertNotEqual(self.js('selectedDate'),before)
        self.assertTrue(self.js('dateNavigable'))

    def test_calendar_filters_are_not_task_list_filters(self):
        task=self.schedule.store.add('Completed',date='2026-11-17');self.schedule.store.update(task['id'],done=True)
        self.js('showTasks=false;refresh()');wait()
        self.js("chooseSection('已完成')");wait()
        self.assertEqual(self.js('content.item.children[0].entries.length'),1)
        self.assertFalse(self.root.findChild(QObject,'calendarFilters').isVisible())
        self.assertFalse(self.js('more.visible'))
        self.js("chooseSection('收集箱')");wait()
        self.assertEqual(self.js('content.item.children[0].entries.length'),1)
        self.assertFalse(self.root.findChild(QObject,'unscheduledTasks').isVisible())
        self.js("selectView('周')");wait()
        self.assertTrue(self.root.findChild(QObject,'calendarFilters').isVisible())
        self.assertTrue(self.root.findChild(QObject,'unscheduledTasks').isVisible())
        self.assertEqual(self.js('visibleTasks.length'),0)

    def test_week_columns_scroll_horizontally_and_all_day_strip_is_compact(self):
        self.view.resize(360,600);wait()
        horizontal=self.root.findChild(QObject,'calendarHorizontalScroll')
        self.assertGreater(horizontal.property('contentWidth'),horizontal.width())
        self.assertGreaterEqual(horizontal.property('contentWidth')/7,88)
        self.assertEqual(self.js('content.item.allDayHeight'),29)
        self.schedule.google.data['cache']['g']['events'].pop('a')
        self.js('refresh()');wait()
        self.assertEqual(self.js('content.item.allDayHeight'),24)
        horizontal.setProperty('contentX',88);wait()
        self.assertEqual(horizontal.property('contentX'),88)
        self.assertGreater(self.root.findChild(QObject,'calendarTimeScroll').height(),0)

    def test_narrow_sidebar_overlays_without_shrinking_calendar(self):
        self.view.resize(360,600);wait()
        before=self.js('content.width')
        self.js('toggleSidebar()');wait()
        self.assertTrue(self.js('sidebarDrawer.visible'))
        self.assertEqual(self.js('content.width'),before)
        self.js("chooseSection('收集箱')");wait(250)
        self.assertFalse(self.js('sidebarDrawer.visible'))
        self.js('toggleSidebar();toggleCalendar(\'g\')');wait()
        self.assertTrue(self.js('sidebarDrawer.visible'))
        self.js('chooseDate(today)');wait(250)
        self.assertFalse(self.js('sidebarDrawer.visible'))

    def test_google_edits_use_same_container_and_confirm_unsaved_changes(self):
        self.js('openItem(events[0]);startEditing();changeDraft(\'title\',\'Unsaved Google\')');wait()
        self.assertTrue(self.js('formEditing'))
        self.assertIsNone(self.root.findChild(QObject,'eventEditor'))
        self.assertFalse(self.root.findChild(QObject,'saveDestination').isVisible())
        self.js('closeDetail()');wait()
        self.assertTrue(self.js('discard.visible'));self.assertEqual(self.js('draft.title'),'Unsaved Google')
        self.js('discard.reject();cancelEditing()');wait()
        self.assertTrue(self.js('discard.visible'))
        self.js('discard.discarded()');wait()
        self.assertFalse(self.js('formEditing'))
        self.assertEqual(self.js('detail.title'),'Design review')
        self.js('discard.close();startEditing();changeDraft(\'title\',\'Resize draft\')')
        self.view.resize(360,600);wait()
        self.assertTrue(self.js('detailPopup.visible'))
        self.assertEqual(self.js('draft.title'),'Resize draft')
        save=self.root.findChild(QObject,'saveTask')
        self.assertLessEqual(save.mapToScene(QPointF(save.width(),save.height())).y(),600)
        self.view.grabWindow().save('/tmp/polaris-schedule-refactor-editor.png')

    def test_optional_fields_expand_only_when_needed(self):
        self.js("newTask('2026-11-17','09:00');chooseSaveTarget('g')");wait()
        self.assertFalse(self.js('notesExpanded'));self.assertFalse(self.js('locationExpanded'))
        self.assertTrue(self.root.findChild(QObject,'expandNotes').isVisible())
        self.assertFalse(self.root.findChild(QObject,'taskNotes').isVisible())
        self.js("changeDraft('notes','Existing notes');dirty=false;clearDetail();openTask(snapshot.tasks.filter(function(t){return !!t.notes})[0])");wait()
        self.assertTrue(self.js('notesExpanded'))
        self.assertTrue(self.root.findChild(QObject,'taskNotes').isVisible())

    def test_form_validation_and_operation_errors_stay_in_their_own_layer(self):
        self.js("newTask('bad','09:00');saveDetail()")
        self.assertTrue(self.js('!!fieldErrors.title'));self.assertTrue(self.js('!!fieldErrors.date'))
        self.assertEqual(self.js('error'),'');self.assertEqual(self.js('formError'),'')
        self.js("changeDraft('title','Title');changeDraft('date','2026-11-17')")
        self.assertFalse(self.js('!!fieldErrors.title'));self.assertFalse(self.js('!!fieldErrors.date'))
        self.bridge.fail_write=True
        self.js('saveDetail()');wait()
        self.assertIn('保存失败',self.js('formError'));self.assertEqual(self.js('error'),'')
        self.js("write('google_sync',{})");wait()
        self.assertIn('保存失败',self.js('googleError'));self.assertEqual(self.js('error'),'')

    def test_read_failure_and_missing_connection_are_not_welcome_or_empty_states(self):
        self.bridge.fail_read=True;self.js('refresh()');wait()
        self.assertFalse(self.js('ready'));self.assertEqual(self.js('errorKind'),'read')
        self.assertEqual(self.root.findChild(QObject,'readStateMessage').property('text'),'读取失败')
        self.assertTrue(self.root.findChild(QObject,'retryRead').isVisible())
        self.bridge.fail_read=False;self.js('refresh()');wait()
        self.assertTrue(self.js('ready'));self.assertEqual(self.js('error'),'')
        self.bridge.enabled=False;self.bridge.changed.emit();wait()
        self.assertFalse(self.root.findChild(QObject,'retryRead').isVisible())
        self.assertIn('组件连接',self.root.findChild(QObject,'readStateMessage').property('text'))

    def test_result_read_failure_keeps_progress_and_requires_explicit_refresh(self):
        self.js("newTask('2026-11-17','09:00');chooseSaveTarget('g');changeDraft('title','Pending');saveDetail()");wait()
        operation=self.js('detailOperationId')
        self.assertTrue(operation)
        self.bridge.fail_read=True;self.js('refresh()');wait()
        self.assertTrue(self.js('operationReadFailed'));self.assertTrue(self.js('saving'))
        self.assertEqual(self.js('detailOperationId'),operation)
        self.assertIn('读取提交结果失败',self.js('formError'));self.assertEqual(self.js('error'),'')
        count=len([a for a,p in self.bridge.calls if a=='get']);wait(600)
        self.assertEqual(len([a for a,p in self.bridge.calls if a=='get']),count)
        self.bridge.fail_read=False
        self.schedule.google.event_operation={'id':operation,'status':'succeeded','error':''}
        self.js('refresh()');wait()
        self.assertIsNone(self.js('detail'));self.assertFalse(self.js('saving'))

    def test_late_read_result_does_not_repopulate_a_disconnected_view(self):
        self.js('refresh()')
        self.bridge.enabled=False;self.bridge.changed.emit();wait()
        self.assertFalse(self.js('ready'))
        self.assertEqual(self.js('(snapshot.tasks||[]).length'),0)

    def test_google_settings_show_only_relevant_connection_stage(self):
        self.js('google.open()');wait()
        self.assertFalse(self.root.findChild(QObject,'googleConnectionForm').isVisible())
        self.assertFalse(self.js('google.showInstructions'))
        self.js('google.changingConnection=true');wait()
        self.assertTrue(self.root.findChild(QObject,'googleConnectionForm').isVisible())
        self.schedule.google.authorizing=True
        self.js('refresh()');wait()
        self.assertFalse(self.root.findChild(QObject,'googleConnectionForm').isVisible())
        self.schedule.google.authorizing=False;self.schedule.google.data['connected']=False
        self.js('google.close();refresh()');wait();self.js('google.open()');wait()
        self.assertTrue(self.root.findChild(QObject,'googleConnectionForm').isVisible())

    def test_empty_lists_have_context_specific_messages(self):
        self.root.setProperty('today','2026-11-17')
        for section,expected in (('已完成','暂无已完成任务'),('待重新安排','暂无逾期任务')):
            self.js("chooseSection('"+section+"')");wait()
            self.assertEqual(self.root.findChild(QObject,'agendaEmptyMessage').property('text'),expected)
        self.js("searchFor('No matching entry')");wait()
        self.assertEqual(self.root.findChild(QObject,'agendaEmptyMessage').property('text'),'没有匹配结果')

    def test_dismissed_undo_feedback_does_not_clear_undo_capability(self):
        identity=self.schedule.store.tasks()[0]['id']
        self.js("write('delete',{identity:'"+identity+"'},true)");wait()
        self.assertTrue(self.js('undoNotice'));self.assertTrue(self.js('snapshot.canUndo'))
        self.js('undoNotice=false')
        self.assertTrue(self.js('snapshot.canUndo'))
        self.js("write('undo_delete',{})");wait()
        self.assertTrue(any(t['id']==identity for t in self.schedule.store.tasks()))

    def test_completed_filter_only_appears_where_it_changes_results(self):
        for section in ('收集箱','待重新安排','已完成'):
            self.js("chooseSection('"+section+"');more.open()");wait()
            self.assertEqual(self.js('completedFilter.height'),0)
            self.js('more.close()')
        self.js("chooseSection('我的一天');more.open()");wait()
        self.assertEqual(self.js('more.width'),200)
        self.assertLessEqual(self.js('moreButton.mapToItem(root,more.x,0).x+more.width'),self.view.width())
        self.assertGreater(self.js('completedFilter.height'),0)
        item=self.root.findChild(QObject,'showCompleted')
        point=item.mapToScene(QPointF(item.width()/2,item.height()/2))
        for kind,buttons in ((QEvent.MouseButtonPress,Qt.LeftButton),(QEvent.MouseButtonRelease,Qt.NoButton)):
            QGuiApplication.sendEvent(self.view,QMouseEvent(kind,point,point,Qt.LeftButton,buttons,Qt.NoModifier))
        wait()
        self.assertTrue(self.js('showDone'))
        self.js('more.close()')

    def test_google_detail_delete_does_not_require_entering_editor(self):
        self.js('openItem(events[0])');wait()
        self.assertFalse(self.js('formEditing'))
        self.assertTrue(self.root.findChild(QObject,'deleteGoogleEvent').isVisible())
        self.js('confirmDelete()');wait()
        self.assertTrue(self.js('deleteConfirm.visible'))
        self.js('deleteConfirm.accept()');wait()
        self.assertTrue(any(a=='google_delete_event' for a,p in self.bridge.calls))
        self.assertTrue(self.js('saving'))

    def test_cross_year_range_and_icon_descriptions(self):
        self.assertEqual(self.js("Cal.periodTitle('2026-12-30','周')"),'2026 年 12 月 28 日 — 2027 年 1 月 3 日')
        self.assertEqual(self.js("Cal.periodTitle('2026-11-17','周')"),'2026 年 11 月 16 日 — 22 日')
        self.assertEqual(self.root.findChild(QObject,'toggleSidebar').property('description'),'展开或收起侧栏')
        self.assertEqual(self.root.findChild(QObject,'moreOperations').property('description'),'更多操作')

    def click_item(self,item):
        self.assertIsNotNone(item)
        point=item.mapToScene(QPointF(item.width()/2,item.height()/2))
        for kind,buttons in ((QEvent.MouseButtonPress,Qt.LeftButton),(QEvent.MouseButtonRelease,Qt.NoButton)):
            QGuiApplication.sendEvent(self.view,QMouseEvent(kind,point,point,Qt.LeftButton,buttons,Qt.NoModifier))
        wait()

    def visual_item(self,item,name):
        if item.objectName()==name:return item
        for child in item.childItems():
            found=self.visual_item(child,name)
            if found is not None:return found

    def test_overdue_row_move_to_today_works_in_wide_and_narrow_views(self):
        for width in (1280,360):
            self.view.resize(width,650)
            today=self.js('today');yesterday=self.js('Cal.shift(today,-1)')
            task=self.schedule.store.add('Move this '+str(width),date=yesterday,time='15:20')
            self.js("refresh()");wait();self.js("chooseSection('待重新安排')");wait()
            button=self.visual_item(self.root,'moveToday_'+task['id'])
            self.assertTrue(button.isVisible())
            self.assertLessEqual(button.mapToScene(QPointF(button.width(),0)).x(),width)
            grip=self.visual_item(self.root,'taskGrip_'+task['id'])
            if width<760:self.assertFalse(grip.isVisible())
            self.click_item(button)
            moved=self.schedule.store.get(task['id'])
            self.assertEqual(moved['date'],today);self.assertEqual(moved['time'],'15:20')
            self.assertEqual(self.js('section'),'待重新安排');self.assertEqual(self.js('viewMode'),'计划')
            self.assertIsNone(self.js('detail'))

    def test_all_overdue_move_to_today_preserves_times_and_excludes_other_tasks(self):
        today=self.js('today');yesterday=self.js('Cal.shift(today,-1)');tomorrow=self.js('Cal.shift(today,1)')
        timed=self.schedule.store.add('Old timed',date=yesterday,time='08:45')
        untimed=self.schedule.store.add('Old untimed',date=yesterday)
        done=self.schedule.store.add('Completed old',date=yesterday,time='11:00');self.schedule.store.update(done['id'],done=True)
        future=self.schedule.store.add('Future',date=tomorrow,time='12:00')
        due=self.schedule.store.add('Today',date=today,time='13:00')
        inbox=self.schedule.store.add('Inbox')
        before_google=self.schedule.google.snapshot()['events']
        self.js("refresh()");wait();self.js("chooseSection('待重新安排')");wait()
        self.click_item(self.visual_item(self.root,'moveAllOverdueToday'))
        self.assertEqual(self.schedule.store.get(timed['id'])['date'],today)
        self.assertEqual(self.schedule.store.get(timed['id'])['time'],'08:45')
        self.assertEqual(self.schedule.store.get(untimed['id'])['date'],today)
        self.assertEqual(self.schedule.store.get(untimed['id'])['time'],'')
        for task in (done,future,due,inbox):
            current=self.schedule.store.get(task['id'])
            self.assertEqual(current['date'],task['date']);self.assertEqual(current['time'],task['time'])
        self.assertEqual(self.schedule.google.snapshot()['events'],before_google)
        self.assertFalse(self.js('movingOverdue'))
        self.assertEqual(self.js('content.item.children[0].tasks.length'),0)
        self.assertEqual(len([a for a,p in self.bridge.calls if a=='move_overdue']),1)

    def test_failed_bulk_reschedule_keeps_overdue_tasks_and_releases_button(self):
        task=self.schedule.store.add('Retain overdue',date=self.js('Cal.shift(today,-1)'),time='08:30')
        self.js("refresh()");wait();self.js("chooseSection('待重新安排')");wait()
        self.bridge.fail_write=True
        self.click_item(self.visual_item(self.root,'moveAllOverdueToday'))
        self.assertEqual(self.schedule.store.get(task['id']),task)
        self.assertFalse(self.js('movingOverdue'))
        self.assertIn('保存失败',self.js('error'))
        self.assertTrue(self.visual_item(self.root,'moveAllOverdueToday').isEnabled())

    def test_overdue_task_can_be_dragged_to_sidebar_mini_calendar(self):
        today=self.js('today')
        task=self.schedule.store.add('Drag overdue',date=self.js('Cal.shift(today,-1)'),time='14:30')
        self.js('refresh()');wait();self.js("selectedDate=today;chooseSection('待重新安排')");wait()
        grip=self.visual_item(self.root,'taskGrip_'+task['id'])
        target=self.visual_item(self.root,'miniDay_'+today)
        self.assertTrue(grip.isVisible());self.assertTrue(target.isVisible())
        start=grip.mapToScene(QPointF(grip.width()/2,grip.height()/2));end=target.mapToScene(QPointF(target.width()/2,target.height()/2))
        def send(kind,point,button,buttons):QGuiApplication.sendEvent(self.view,QMouseEvent(kind,point,point,button,buttons,Qt.NoModifier))
        send(QEvent.MouseButtonPress,start,Qt.LeftButton,Qt.LeftButton)
        for step in range(1,26):
            send(QEvent.MouseMove,start+(end-start)*(step/25),Qt.NoButton,Qt.LeftButton);wait(2)
        send(QEvent.MouseButtonRelease,end,Qt.LeftButton,Qt.NoButton);wait()
        moved=self.schedule.store.get(task['id'])
        self.assertEqual(moved['date'],today);self.assertEqual(moved['time'],'14:30')
        self.assertEqual(self.js('section'),'待重新安排');self.assertEqual(self.js('viewMode'),'计划')

    def test_header_creation_and_contracts(self):
        button=self.root.findChild(QObject,'createTask');point=button.mapToScene(QPointF(button.width()/2,button.height()/2))
        for kind,buttons in [(QEvent.MouseButtonPress,Qt.LeftButton),(QEvent.MouseButtonRelease,Qt.NoButton)]:
            QGuiApplication.sendEvent(self.view,QMouseEvent(kind,point,point,Qt.LeftButton,buttons,Qt.NoModifier))
        wait();self.assertIsNotNone(self.js('detail'))
        self.js("changeDraft('title','Header task')");self.js('saveDetail()');wait()
        self.assertTrue(any(t['title']=='Header task' for t in self.schedule.store.tasks()))
        self.assertIsNone(self.root.findChild(QObject,'scheduleAppQuickAdd'))
        required=json.loads((PACKAGE/'polaris-application.json').read_text())['requires'];ops=self.schedule.describe()['operations']
        for alias,req in required.items():
            self.assertEqual(ops[alias]['applicationBinding'],'instance')
            self.assertIn(req['contract'],ops[alias]['provides'])

if __name__=='__main__':unittest.main()
