# draw.io 文档组件

保存完整的原生 draw.io XML、草稿名称、当前文件位置和版本号。多页、分组、图层、样式、图片、自定义属性及压缩页面均按原始 XML 文本保留；不把文档转换为有限符号集合。组件无界面，无 Qt 依赖，编辑和撤销重做由应用内的官方 draw.io 编辑器负责。

每个组件实例拥有独立文档和数据目录，重启恢复 `draft.json`。旧版节点/连线草稿在首次读取时转换为原生 XML，原文件逐字节保存在 `draft.legacy.json`，之后不再执行迁移。现有备份不会被覆盖。

公开操作均声明 `applicationBinding: instance`，由应用绑定具体实例并按平台规则授权。

| 操作 | 权限 | 参数与结果 |
| --- | --- | --- |
| `get_state` | read | 返回 `{xml, title, location, revision}` |
| `replace_xml` | write | `{xml, title?}`；保存草稿，保留当前文件位置，返回状态 |
| `new_document` | write | `{title?}`；建立空白原生文档并清空文件位置，返回状态 |
| `export_drawio` | read | 返回完整原始 `{xml}` |
| `save_drawio` | write | `{location?, xml?}`；保存到所选或当前文件，返回状态 |
| `load_drawio` | write | `{location}`；读取完整文件并更新草稿和当前位置，返回状态 |
| `save_export` | write | `{location, data}`；保存官方编辑器导出的 data URI，返回 `{location}` |

文件位置使用本机绝对 `file:` URL。文件以 UTF-8 字节读写，保留 XML 文本中的换行和 BOM；保存文件采用临时文件加原子替换。XML 检查只验证文档及页面的基础结构，不重写 XML。`get_state`、`save_drawio`、`load_drawio` 的能力修订号为 2，应用需重新授权更新后的语义。

保存先写入所选文件，再更新草稿元数据。若随后草稿写入失败，所选文件已保存，错误将明确说明；组件保留原有内存状态和草稿记录。

`save_export` 支持 PNG、JPEG、WebP、SVG、HTML、PDF、XML 的 base64 或 URL 编码 data URI，按解码后的字节原子写入，不改变当前文档、文件位置或版本号。
