# Official draw.io embed

`editor.html` is the local host page. It embeds the official editor from
`https://embed.diagrams.net` using its Minimal theme (`ui=min`). The supported
`format=0` and `sb=0` parameters hide the format panel and initial scrollbars;
the official shape palette and compact toolbar remain available. Drawing, routing,
selection, keyboard handling, and the editor menus belong to draw.io; no copy of
the draw.io engine is bundled here. Initial loading requires network access.

The local page connects once to Qt WebChannel's `drawioHost` object:

- `receive(messageJson)` receives editor events, including the local `host-ready` event.
- `actionToEditor(messageJson)` sends official JSON actions to the iframe.
- `window.polarisDrawio.receive(action)` is the local action entry point.
- `window.polarisDrawio.showError(message)` displays a native-host error.

Inbound iframe messages must come from the exact iframe window and the exact
`https://embed.diagrams.net` origin. The wrapper forwards the official JSON
messages unchanged. A `load` acknowledgement dismisses the loading page. There
is no automatic reload or time limit; the user can reload explicitly.

The host handles `configure`, `init`, `load`, `autosave`, `save`, `export`,
`openLink`, and `shortcut` messages and owns document persistence and file dialogs.
The iframe's `configure=1` handshake allows the host to send supported editor
configuration before the editor starts. `suppressNewWindows=1` routes links to
the host.

The bridge script is supplied by the installed Qt runtime at
`qrc:///qtwebchannel/qwebchannel.js`. No additional native bridge transport is used.

Primary references:

- [Official embed protocol](https://www.drawio.com/docs/reference/embed-mode/)
- [Editor URL parameters](https://www.drawio.com/docs/reference/supported-url-parameters/)
- [Editor configuration](https://www.drawio.com/docs/reference/configure-diagram-editor/)
- [Qt WebChannel JavaScript API](https://doc.qt.io/qt-6.8/qtwebchannel-javascript.html)

The wrapper is application source. The remote editor is provided by draw.io and
is not included or relicensed by this package.
