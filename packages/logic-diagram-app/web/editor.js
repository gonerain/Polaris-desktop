/* Polaris' host wrapper. The editor itself is served by draw.io. */
(() => {
  "use strict";

  const editorOrigin = "https://embed.diagrams.net";
  const editorUrl = new URL(editorOrigin + "/");
  const parameters = {
    embed: "1",
    proto: "json",
    configure: "1",
    libraries: "1",
    ui: "min",
    format: "0",
    sb: "0",
    lang: "zh",
    spin: "1",
    noExitBtn: "1",
    saveAndExit: "0",
    suppressNewWindows: "1"
  };
  for (const [key, value] of Object.entries(parameters)) editorUrl.searchParams.set(key, value);

  const frame = document.getElementById("drawio-editor");
  const overlay = document.getElementById("connection-state");
  const title = document.getElementById("connection-title");
  const description = document.getElementById("connection-message");
  const reloadButton = document.getElementById("reload-editor");
  let host;
  let diagramLoaded = false;

  function showState(heading, message) {
    title.textContent = heading;
    description.textContent = message;
    overlay.hidden = false;
  }

  function showError(message) {
    showState("draw.io 尚未就绪", message);
  }

  function receive(action) {
    if (!action || typeof action !== "object" || Array.isArray(action) || typeof action.action !== "string") {
      throw new TypeError("编辑器操作必须是包含 action 的 JSON 对象。");
    }
    frame.contentWindow.postMessage(JSON.stringify(action), editorOrigin);
  }

  window.polarisDrawio = Object.freeze({ receive, showError });

  window.addEventListener("message", (event) => {
    if (event.origin !== editorOrigin || event.source !== frame.contentWindow || !host) return;
    if (typeof event.data !== "string") return;
    let message;
    try {
      message = JSON.parse(event.data);
    } catch {
      return;
    }
    if (!message || typeof message !== "object" || Array.isArray(message)) return;
    if (typeof message.event !== "string" && typeof message.error !== "string") return;

    if (message.error) {
      showError(String(message.error));
    } else if (message.event === "configure") {
      showState("正在初始化 draw.io…", "正在载入编辑器配置。");
    } else if (message.event === "init") {
      showState("正在载入逻辑图…", "编辑器已连接，正在读取图文档。");
    } else if (message.event === "load") {
      diagramLoaded = true;
      overlay.hidden = true;
    }

    host.receive(JSON.stringify(message));
  });

  frame.addEventListener("error", () => {
    showError("无法加载官方 draw.io 编辑器。请检查网络连接后重新加载。");
  });
  window.addEventListener("offline", () => {
    if (!diagramLoaded) showError("网络连接不可用。恢复网络后，请点击重新加载。");
  });
  window.addEventListener("online", () => {
    if (!diagramLoaded) showState("网络已恢复", "点击重新加载，以连接官方 draw.io 编辑器。");
  });
  reloadButton.addEventListener("click", () => window.location.reload());

  if (typeof window.QWebChannel !== "function" || !window.qt || !window.qt.webChannelTransport) {
    showError("编辑器通信未就绪，请重新加载应用。");
    return;
  }

  new window.QWebChannel(window.qt.webChannelTransport, (channel) => {
    host = channel.objects.drawioHost;
    if (!host || typeof host.receive !== "function" || !host.actionToEditor) {
      showError("编辑器通信未就绪，请重新加载应用。");
      return;
    }
    host.actionToEditor.connect((messageJson) => {
      try {
        receive(JSON.parse(messageJson));
      } catch (error) {
        showError(String(error));
      }
    });
    host.receive(JSON.stringify({ event: "host-ready" }));
    frame.src = editorUrl.href;
    if (navigator.onLine === false) showError("网络连接不可用。恢复网络后，请点击重新加载。");
  });
})();
