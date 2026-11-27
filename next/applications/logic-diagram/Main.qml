import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtWebEngine
import QtWebChannel

Item {
    id: application
    objectName: "logicDiagramApplication"
    implicitWidth: 1200; implicitHeight: 760
    property int previousWindowVisibility: Window.Windowed
    Controller { id: controller }
    QtObject {
        id: nativeHost
        WebChannel.id: "drawioHost"
        signal actionToEditor(string messageJson)
        function receive(messageJson) { controller.receive(messageJson) }
    }
    WebChannel { id: channel; registeredObjects: [nativeHost] }
    WebEngineProfile { id: browserProfile; offTheRecord: true }
    WebEngineView {
        id: browser; objectName: "officialWebEngineView"
        anchors.fill: parent
        url: Qt.resolvedUrl("web/editor.html")
        profile: browserProfile
        webChannel: channel
        backgroundColor: "#f7f8fa"
        settings.localContentCanAccessRemoteUrls: true
        settings.javascriptCanAccessClipboard: true
        settings.javascriptCanPaste: true
        settings.fullScreenSupportEnabled: true
        onLoadingChanged: function(info) {
            if(info.status===WebEngineView.LoadFailedStatus) controller.showError(info.errorString)
        }
        onRenderProcessTerminated: function(status,code) { controller.showError("网页编辑器已退出，请重新加载（"+code+"）") }
        onContextMenuRequested: function(request) {
            if(request.isContentEditable) return
            request.accepted=true; fileMenu.popup(request.x,request.y)
        }
        onFullScreenRequested: function(request) {
            var window=application.Window.window
            request.accept()
            if(request.toggleOn) {
                application.previousWindowVisibility=window.visibility
                window.showFullScreen()
            } else window.visibility=application.previousWindowVisibility
        }
        onNavigationRequested: function(request) {
            if(request.isMainFrame && request.url.toString()!==Qt.resolvedUrl("web/editor.html").toString()) request.reject()
        }
    }
    Menu {
        id: fileMenu
        MenuItem { text: "新建图文档 · Ctrl+N"; onTriggered: confirmNew.open() }
        MenuItem { text: "打开 .drawio · Ctrl+O"; onTriggered: controller.openDocument() }
        MenuItem { text: "保存 · Ctrl+S"; onTriggered: controller.requestSave(false) }
        MenuItem { text: "另存为 · Ctrl+Shift+S"; onTriggered: controller.requestSave(true) }
        MenuSeparator {}
        MenuItem { text: "重新加载编辑器"; onTriggered: controller.reloadEditor() }
    }
    FileDialog {
        id: saveDialog; objectName: "diagramSaveFileDialog"
        title: "保存 draw.io 文档"; fileMode: FileDialog.SaveFile
        nameFilters: ["draw.io 文档 (*.drawio)"]; defaultSuffix: "drawio"
        onAccepted: controller.saveFile(selectedFile.toString())
    }
    FileDialog {
        id: openDialog; objectName: "diagramOpenFileDialog"
        title: "打开 draw.io 文档"; fileMode: FileDialog.OpenFile
        nameFilters: ["draw.io 文档 (*.drawio *.xml)"]
        onAccepted: controller.openFile(selectedFile.toString())
    }
    FileDialog {
        id: assetDialog; objectName: "diagramExportFileDialog"
        title: "导出图形"; fileMode: FileDialog.SaveFile
        nameFilters: ["所有文件 (*)"]
        onAccepted: controller.saveAsset(selectedFile.toString())
    }
    Dialog {
        id: confirmNew; title: "新建图文档"; modal: true; focus: true
        anchors.centerIn: parent; width: Math.min(420,application.width-40)
        standardButtons: Dialog.Ok | Dialog.Cancel
        Text { width: parent.width; text: "新建将替换当前草稿。需要保留文件时，请先保存。"; wrapMode: Text.Wrap; font.pixelSize: 15 }
        onAccepted: controller.newDocument()
    }
    Dialog {
        id: errorDialog; objectName: "diagramErrorDialog"
        title: "操作未完成"; modal: true; focus: true
        anchors.centerIn: parent; width: Math.min(480,application.width-40)
        standardButtons: Dialog.Close
        property string message: ""
        Text { width: parent.width; text: errorDialog.message; textFormat: Text.PlainText; wrapMode: Text.Wrap; font.pixelSize: 15 }
    }
    Rectangle {
        anchors.fill: parent; color: "#f7f8fa"
        visible: !controller.stateReady
        Column {
            anchors.centerIn: parent; width: Math.min(420,parent.width-40); spacing: 16
            Text { width: parent.width; text: controller.lastError || "正在读取本机图文档…"; color: "#344963"; font.pixelSize: 16; wrapMode: Text.Wrap }
            Button { text: "重新读取"; enabled: !controller.busy; onClicked: controller.refresh() }
        }
    }
    Connections {
        target: controller
        function onEditorAction(messageJson) { nativeHost.actionToEditor(messageJson) }
        function onSaveRequested(location) { saveDialog.selectedFile=location; saveDialog.open() }
        function onOpenRequested() { openDialog.open() }
        function onAssetSaveRequested(filename) { assetDialog.selectedFile=controller.suggestedAssetFile(filename); assetDialog.open() }
        function onNewRequested() { confirmNew.open() }
        function onReloadRequested() { browser.reload() }
        function onExternalLinkRequested(location) { Qt.openUrlExternally(location) }
        function onErrorOccurred(message) { errorDialog.message=message; errorDialog.open() }
    }
}
