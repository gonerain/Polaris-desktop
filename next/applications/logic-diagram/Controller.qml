import QtQuick
import QtCore

QtObject {
    id: controller
    objectName: "logicDiagramController"
    property var snapshot: ({xml:"",title:"逻辑图",location:"",revision:0})
    property bool stateReady: false
    property bool editorReady: false
    property bool editorInitialized: false
    property bool bridgeReady: false
    readonly property bool active: appCapabilities.active
    readonly property bool ready: active && stateReady && editorReady
    readonly property bool busy: requestId.length>0
    property string lastError: ""
    property string status: "正在连接官方 draw.io 编辑器…"
    property string requestId: ""
    property int serial: 0
    property var current: null
    property var queue: []
    property var pendingSave: null
    property var pendingAsset: null
    property bool reloadAfterRefresh: false

    signal editorAction(string messageJson)
    signal saveRequested(string suggestedLocation)
    signal openRequested()
    signal assetSaveRequested(string filename)
    signal errorOccurred(string message)
    signal externalLinkRequested(string location)
    signal exportFinished(string messageJson)
    signal newRequested()
    signal reloadRequested()

    function send(action) { if(bridgeReady) editorAction(JSON.stringify(action)) }
    function showError(message) {
        lastError=String(message); status=lastError
        errorOccurred(lastError)
    }
    function suggestedFile() {
        if(snapshot.location) return snapshot.location
        var name=(snapshot.title || "逻辑图").replace(/[<>:"/\\|?*\x00-\x1f]/g,"_").replace(/[ .]+$/g,"") || "逻辑图"
        return StandardPaths.writableLocation(StandardPaths.DocumentsLocation).toString().replace(/\/+$/g,"")+"/"+encodeURIComponent(name)+".drawio"
    }
    function suggestedAssetFile(filename) {
        var name=filename.replace(/[<>:"/\\|?*\x00-\x1f]/g,"_").replace(/[ .]+$/g,"")
        return StandardPaths.writableLocation(StandardPaths.DocumentsLocation).toString().replace(/\/+$/g,"")+"/"+encodeURIComponent(name)
    }
    function enqueue(command) {
        var next=queue.slice()
        if(command.kind==="draft" && next.length && next[next.length-1].kind==="draft") next[next.length-1]=command
        else next.push(command)
        queue=next; pump()
    }
    function refresh() {
        if(!active) return
        if(current && current.alias==="get") return
        if(queue.some(function(item) { return item.alias==="get" })) return
        var next=queue.slice(); next.unshift({kind:"get",alias:"get",params:{}}); queue=next
        pump()
    }
    function pump() {
        if(busy || !active || !queue.length) return
        if(!stateReady && queue[0].kind!=="get") return
        var next=queue.slice(); current=next.shift(); queue=next
        serial++; requestId="drawio-"+serial
        appCapabilities.call(current.alias,current.params,requestId)
    }
    function loadEditor() {
        if(!active || !editorInitialized || !stateReady || editorReady) return
        send({action:"load",xml:snapshot.xml,title:snapshot.title,autosave:1,modified:0,
              noExitBtn:1,saveAndExit:0,exportProtocol:true,fit:1})
    }
    function complete(id,resultJson) {
        if(id!==requestId) return
        var finished=current
        try {
            var result=JSON.parse(resultJson)
            if(finished.kind!=="asset") { snapshot=result; stateReady=true }
            current=null; requestId=""; lastError=""
            if(finished.kind==="get") {
                if(reloadAfterRefresh) { editorReady=false; reloadAfterRefresh=false }
                loadEditor()
            } else if(finished.kind==="new" || finished.kind==="open") loadEditor()
            else if(finished.kind==="save") {
                status="已保存："+snapshot.location
                send({action:"status",message:"已保存",modified:false})
            } else if(finished.kind==="asset") status="已导出："+result.location
            else if(finished.kind==="draft") status="草稿已自动保存"
            pump()
        } catch(error) { fail(id,String(error)) }
    }
    function fail(id,message) {
        if(id!==requestId) return
        if(current && (current.kind==="get" || current.kind==="new" || current.kind==="open")) stateReady=false
        current=null; requestId=""
        showError(message)
        send({action:"spinner",show:false})
        pump()
    }
    function requestEditorSave(purpose) {
        if(!ready) { showError("请等待 draw.io 编辑器载入完成"); return }
        pendingSave=purpose
        send({action:"invokeAction",actionName:"save"})
    }
    function requestSave(asNew) {
        if(!ready) return
        if(asNew || !snapshot.location) saveRequested(suggestedFile())
        else requestEditorSave({kind:"save"})
    }
    function saveFile(location) { requestEditorSave({kind:"save",location:location}) }
    function saveAsset(location) {
        if(!pendingAsset) return
        var asset=pendingAsset; pendingAsset=null
        enqueue({kind:"asset",alias:"export",params:{location:location,data:asset.data}})
    }
    function openDocument() { if(active && stateReady) openRequested() }
    function openFile(location) {
        editorReady=false; pendingSave=null
        enqueue({kind:"open",alias:"open",params:{location:location}})
    }
    function newDocument() {
        editorReady=false; pendingSave=null
        enqueue({kind:"new",alias:"new",params:{}})
    }
    function reloadEditor() {
        editorReady=false; editorInitialized=false; bridgeReady=false; pendingSave=null
        reloadRequested()
    }
    function receive(messageJson) {
        var message
        try { message=JSON.parse(messageJson) }
        catch(error) { showError("编辑器返回了无效消息"); return }
        if(!message || typeof message!=="object") return
        if(message.error) { pendingSave=null; showError(message.error); return }
        if(message.event==="host-ready") {
            bridgeReady=true; editorInitialized=false; editorReady=false
        } else if(message.event==="configure") {
            send({action:"configure",config:{preserveViewState:true,defaultPageVisible:false,suppressNewWindows:true,
                hideMenuItems:["print"],passThroughKeys:[
                    {key:"n",ctrl:true,shift:false,alt:false,command:"new"},
                    {key:"o",ctrl:true,shift:false,alt:false,command:"open"},
                    {key:"s",ctrl:true,shift:false,alt:false,command:"save"},
                    {key:"s",ctrl:true,shift:true,alt:false,command:"saveAs"}
                ]}})
        } else if(message.event==="init") {
            editorInitialized=true; loadEditor()
        } else if(message.event==="load") {
            editorReady=true; lastError=""; status="draw.io 已就绪"
        } else if(message.event==="autosave") {
            if(editorReady && typeof message.xml==="string") enqueue({kind:"draft",alias:"replace",params:{xml:message.xml}})
        } else if(message.event==="save") {
            if(typeof message.xml!=="string") { showError("编辑器未提供可保存的图文档"); return }
            if(pendingSave) {
                var purpose=pendingSave; pendingSave=null
                var params={xml:message.xml}
                if(purpose.location) params.location=purpose.location
                enqueue({kind:"save",alias:"save",params:params})
            } else if(snapshot.location) enqueue({kind:"save",alias:"save",params:{xml:message.xml}})
            else { enqueue({kind:"draft",alias:"replace",params:{xml:message.xml}}); saveRequested(suggestedFile()) }
        } else if(message.event==="export") {
            exportFinished(messageJson)
            if(message.filename && typeof message.data==="string") {
                var data=message.data
                if(data.indexOf("data:")!==0) {
                    var mime={svg:"image/svg+xml",html:"text/html",xml:"application/xml"}[message.format]
                    if(!mime) { showError("编辑器返回了不支持的导出格式："+message.format); return }
                    data="data:"+mime+";charset=utf-8,"+encodeURIComponent(data)
                }
                pendingAsset={data:data}; assetSaveRequested(message.filename)
            }
        } else if(message.event==="shortcut") {
            if(message.command==="new") newRequested()
            else if(message.command==="open") openDocument()
            else if(message.command==="save") requestSave(false)
            else if(message.command==="saveAs") requestSave(true)
        } else if(message.event==="openLink" && typeof message.href==="string") {
            if(/^https?:\/\//i.test(message.href)) externalLinkRequested(message.href)
        }
    }

    property Connections capabilityEvents: Connections {
        target: appCapabilities
        function onCompleted(id,resultJson) { controller.complete(id,resultJson) }
        function onFailed(id,message) { controller.fail(id,message) }
        function onChanged() {
            if(!controller.active) {
                if(controller.current && controller.current.kind==="draft") {
                    var next=controller.queue.slice(); next.unshift(controller.current); controller.queue=next
                }
                if(controller.current && (controller.current.kind==="new" || controller.current.kind==="open")) controller.reloadAfterRefresh=true
                controller.current=null; controller.requestId=""; controller.stateReady=false
            } else controller.refresh()
        }
    }
    Component.onCompleted: refresh()
}
