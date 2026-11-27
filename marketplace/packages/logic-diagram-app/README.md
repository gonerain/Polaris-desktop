# 逻辑图应用

应用在北极星画布中嵌入官方 `https://embed.diagrams.net/` 编辑器，采用中文 Minimal 界面。图形库、连线、分组、图层、多页、无限画布、样式和编辑快捷键由官方编辑器提供。

本机需要 Qt WebEngine（`PySide6-Addons`），每次重新载入官方编辑器需要联网。应用不打包 draw.io 前端。网页通信通过 Qt WebChannel 与来源受限的 iframe `postMessage` 完成。

## 文档与文件

`org.polaris.logic-diagram` 组件保存完整原生 XML，应用负责界面和能力调用。官方编辑器的 autosave 事件会把当前图文档写入本机草稿；关闭并重新打开应用继续读取该草稿。

- `Ctrl+N`：新建图文档（确认后替换当前草稿）。
- `Ctrl+O`：打开本机 `.drawio` / `.xml`。
- `Ctrl+S`：保存原生文件；首次保存选择路径。
- `Ctrl+Shift+S`：另存为原生文件。
- 其余编辑快捷键由官方 draw.io 处理，包括撤销、重做、复制、粘贴、分组和缩放。

保存通过官方 Save 动作提交正在编辑的标签，再把完整 XML 交给本机组件写入。官方导出菜单通过嵌入协议交回数据，由本机文件对话框选择路径，再交组件写入文件；选区 XML 等导出保留官方生成的内容。原生 `.drawio` 保存不会把文档转换成自定义节点模型。PNG、JPEG、WebP、SVG、HTML 等导出取决于官方编辑器自身支持；PDF 等依赖 draw.io 服务的功能仍受官方部署配置限制。

网页外层的右键菜单提供本机新建、打开、保存、另存为和重新加载。图形上的右键菜单由官方编辑器处理。

## 应用能力连接

| 别名 | 组件操作 | 权限 |
| --- | --- | --- |
| `get` | `get_state` | 读取 |
| `replace` | `replace_xml` | 写入 |
| `new` | `new_document` | 写入 |
| `open` | `load_drawio` | 写入 |
| `save` | `save_drawio` | 写入 |
| `export` | `save_export` | 写入 |

## 验证

`node --test next/applications/logic-diagram/web/tests/editor.test.cjs` 检查网页桥接。Python 测试覆盖组件原始 XML 保真、旧草稿迁移及应用保存队列。设置 `POLARIS_DRAWIO_LIVE=1` 可运行 `next/tests/test_logic_diagram_view.py`，通过真正的官方编辑器验证多页、分组、编辑自动保存和本机文件保存；需要网络及图形环境。
