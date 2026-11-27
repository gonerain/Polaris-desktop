const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "..", "editor.js"), "utf8");
const origin = "https://embed.diagrams.net";

function wrapper({ online = true, channelAvailable = true } = {}) {
  const windowEvents = new Map();
  const elements = new Map();
  const posts = [];
  const received = [];
  const order = [];
  let connect;
  let nativeAction;
  let channelCount = 0;
  let reloads = 0;

  for (const id of ["drawio-editor", "connection-state", "connection-title", "connection-message", "reload-editor"]) {
    elements.set(id, {
      hidden: false,
      textContent: "",
      events: new Map(),
      addEventListener(name, listener) { this.events.set(name, listener); }
    });
  }
  const frame = elements.get("drawio-editor");
  frame.contentWindow = { postMessage(data, targetOrigin) { posts.push({ data: JSON.parse(data), targetOrigin }); } };
  Object.defineProperty(frame, "src", {
    get() { return this.url || ""; },
    set(url) { this.url = url; order.push("navigate"); }
  });
  const host = {
    receive(json) { received.push(JSON.parse(json)); order.push("host-event"); },
    actionToEditor: { connect(listener) { nativeAction = listener; order.push("listener"); } }
  };
  const window = {
    qt: { webChannelTransport: {} },
    location: { reload() { reloads++; } },
    addEventListener(name, listener) { windowEvents.set(name, listener); }
  };
  if (channelAvailable) {
    window.QWebChannel = function (transport, callback) {
      assert.equal(transport, window.qt.webChannelTransport);
      channelCount++;
      connect = () => callback({ objects: { drawioHost: host } });
    };
  }
  vm.runInNewContext(source, {
    window,
    document: { getElementById(id) { return elements.get(id); } },
    navigator: { onLine: online },
    URL
  }, { filename: "editor.js" });

  return {
    window, frame, elements, posts, received, order,
    connect() { connect(); },
    native(action) { nativeAction(JSON.stringify(action)); },
    nativeRaw(json) { nativeAction(json); },
    message(data, messageOrigin = origin, messageSource = frame.contentWindow) {
      windowEvents.get("message")({ data: typeof data === "string" ? data : JSON.stringify(data), origin: messageOrigin, source: messageSource });
    },
    event(name) { windowEvents.get(name)(); },
    reload() { elements.get("reload-editor").events.get("click")(); },
    get channelCount() { return channelCount; },
    get reloads() { return reloads; }
  };
}

test("installs one WebChannel listener before host-ready and official editor navigation", () => {
  const app = wrapper();
  assert.equal(app.frame.src, "");
  assert.equal(app.channelCount, 1);
  assert.equal(app.received.length, 0);
  app.connect();
  assert.deepEqual(app.order, ["listener", "host-event", "navigate"]);
  assert.deepEqual(app.received, [{ event: "host-ready" }]);
  const url = new URL(app.frame.src);
  assert.equal(url.origin, origin);
  for (const [key, value] of Object.entries({ embed: "1", proto: "json", configure: "1", libraries: "1", ui: "min", format: "0", sb: "0", lang: "zh", noExitBtn: "1", saveAndExit: "0", suppressNewWindows: "1" })) {
    assert.equal(url.searchParams.get(key), value);
  }
});

test("only accepts JSON events from the exact official origin and iframe window", () => {
  const app = wrapper();
  app.connect();
  const count = app.received.length;
  app.message({ event: "save", xml: "untrusted" }, origin + ".example");
  app.message({ event: "save", xml: "untrusted" }, origin, {});
  app.message("not JSON");
  app.message("null");
  app.message("[]");
  app.message({ action: "load", xml: "wrong direction" });
  assert.equal(app.received.length, count);
  const message = { event: "autosave", xml: '<mxfile><diagram name="与门 &amp; 或门"/></mxfile>' };
  app.message(message);
  assert.deepEqual(app.received.at(-1), message);
});

test("native actions are encoded without changing XML and target only the official origin", () => {
  const app = wrapper();
  app.connect();
  const action = { action: "load", xml: '<mxGraphModel><root><mxCell value="&lt;中文&gt;"/></root></mxGraphModel>', autosave: 1 };
  app.native(action);
  assert.deepEqual(app.posts, [{ data: action, targetOrigin: origin }]);
  app.nativeRaw("not JSON");
  app.native({ event: "save" });
  assert.equal(app.posts.length, 1);
  assert.equal(app.elements.get("connection-state").hidden, false);
  assert.match(app.elements.get("connection-title").textContent, /尚未就绪/);
});

test("only an acknowledged load dismisses the connecting overlay; editor errors remain visible", () => {
  const app = wrapper();
  app.connect();
  app.message({ event: "configure" });
  app.native({ action: "configure", config: {} });
  app.message({ event: "init" });
  assert.equal(app.elements.get("connection-state").hidden, false);
  app.message({ event: "load" });
  assert.equal(app.elements.get("connection-state").hidden, true);
  app.message({ error: "unknownMessage", data: "invalid action" });
  assert.equal(app.elements.get("connection-state").hidden, false);
  assert.equal(app.elements.get("connection-message").textContent, "unknownMessage");
  assert.deepEqual(app.received.at(-1), { error: "unknownMessage", data: "invalid action" });
});

test("offline startup offers explicit reload and never reloads on network recovery", () => {
  const app = wrapper({ online: false });
  app.connect();
  assert.match(app.elements.get("connection-message").textContent, /网络连接不可用/);
  app.event("online");
  assert.equal(app.reloads, 0);
  app.reload();
  assert.equal(app.reloads, 1);
  app.message({ event: "load" });
  app.event("offline");
  assert.equal(app.elements.get("connection-state").hidden, true);
});

test("missing native WebChannel reports a local error without loading a second bridge", () => {
  const app = wrapper({ channelAvailable: false });
  assert.equal(app.frame.src, "");
  assert.equal(app.channelCount, 0);
  assert.match(app.elements.get("connection-message").textContent, /通信未就绪/);
});
