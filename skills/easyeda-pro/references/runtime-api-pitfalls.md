# `eda.*` 运行时与画布 API 实战避坑清单

本手册汇总了通过内置 CLI `invoke` / `eda.js run` 在编辑器内执行 `eda.*` 画布 API（`SCH_Primitive*`、`PCB_Primitive*`、`LIB_*`、`DMT_*`）及开发扩展插件时最易踩中的高频陷阱。

---

## 1. 坐标系与单位铁律（AI 头号出错点）

| 领域 | 1 单位等于 | 换算关系 | Y 轴方向 |
| --- | --- | --- | --- |
| **原理图（Schematic）** | `0.01 inch` = **`10 mil`** | `1 mm ≈ 3.937 单位`；栅格步进 `10` = `100 mil` | **向上递增（Y-up，第一象限）** |
| **PCB / 封装（Footprint）** | **`1 mil`** | `1 mm ≈ 39.37 单位` | **向上递增（Y-up）** |

- **严禁混用单位**：原理图与 PCB 单位相差整整 **10 倍**！在原理图传 `x = 500` 实际是 `5000 mil (127 mm)`。
- **原理图矩形框 `topLeftY` 陷阱**：因为原理图 Y 轴向上递增，`eda.sch_PrimitiveRectangle.create(topLeftX, topLeftY, width, height, ...)` 中的 `topLeftY` 是矩形**视觉顶边（较大的 Y 值）**，`height` 向**下方（Y 减小方向）**延伸！若想框住 `y ∈ [200, 560]` 的区域，必须传 `topLeftY = 560, height = 360`。
- **背景透明设置**：画分区模块框时，`fillColor` 必须显式传 `"none"`（传 `null` 会应用默认填充色遮挡框内元件）。

---

## 2. 画布 API 异步执行与修改事务模式

1. **所有返回 `Promise` 的 API 必须 `await`**：不加 `await` 得到的是挂起 Promise，且 `console.log` 在 `invoke` 中不作为返回值，必须使用 `return` 返回结果。
2. **文档激活状态前置检查**：画布 API（非 `SCH_Source*`）强依赖当前激活标签页类型匹配：
   - 调 `eda.pcb_Primitive*` 前，确认 `doc.documentType === EDMT_EditorDocumentType.PCB`（或用 `eda.js run --pcb` 自动打开首张 PCB）；
   - 调 `eda.sch_Primitive*` 前，确认对应原理图页已通过 `await eda.dmt_EditorControl.openDocument(pageUuid)` 打开并等待 `await eda.dmt_EditorControl.waitForDocumentReady(tabId)`。
3. **修改已有画布图元必须走 `toAsync()` 事务模式**：
   ```javascript
   const created = await eda.sch_PrimitiveComponent.create(
     { libraryUuid: p.libUuid, uuid: p.uuid },
     p.x, p.y, '', p.rot, false, true, true
   );
   const asyncComp = created.toAsync();
   asyncComp.setState_Designator(p.des);
   await asyncComp.done(); // 必须 await done() 才会真正提交生效
   ```
4. **枚举参数规则与唯一特例**：
   - **常规规则**：PCB 图层等枚举参数必须使用全局枚举成员（如 `EPCB_LayerId.TOP`，不要猜裸数字，先用 `doc api --class-name EPCB_LayerId` 查 `writeAs`）。
   - **重要特例（实测坑点）**：原理图文本对齐枚举 `ESCH_PrimitiveTextAlignMode` **未注入运行时全局上下文**！直接传 `ESCH_PrimitiveTextAlignMode.CENTER_TOP` 会抛 `ReferenceError: is not defined`。调用 `eda.sch_PrimitiveText.create(..., alignMode)` 时必须直接传数字：
     - `1` = `LEFT_TOP`，`2` = `LEFT_MIDDLE`，`4` = `CENTER_TOP`，`5` = `CENTER`，`6` = `CENTER_BOTTOM`，`8` = `RIGHT_MIDDLE`。

---

## 3. 器件查询、图元回读与删除清理坑点

1. **按立创编号批量查库**：
   - 使用 `await eda.lib_Device.getByLcscIds(["C1525", "C2836813"], undefined, true)`（`allowMultiMatch = true`）可一次性拿到 `uuid` 与 `libraryUuid`。
   - `otherProperty` 属性键一律为英文（如 `"Supplier Part"`、`"Manufacturer"`、`"Manufacturer Part"`），切勿使用中文键名。
2. **`sch_PrimitiveComponent.getAll()` 包含电源符号与网络端口**：
   - 返回列表中，电源/地符号（NetFlag）和网络端口（NetPort）也是 Component 对象，其 `getState_Designator()` 为 `null`（不存在 `isNetFlag` 布尔字段）。统计真实电子元器件时必须过滤 `c.getState_Designator() != null`。
3. **读取画布导线几何用 `w.line`，不要调 `getState_Coordinates()`**：
   - `await eda.sch_PrimitiveWire.getAll()` 返回的导线对象直接暴露 `w.line`（如 `[x1, y1, x2, y2]`）与 `w.net`；调用 `w.getState_Coordinates()` 会直接报错。
4. **删除元件不会自动删除关联的导线与网络标签（孤儿残留）**：
   - 无论替换元件还是修改引脚扇出，删除元件前/后必须按引脚邻近坐标一并查找并删除旧的 NetFlag/NetPort（`sch_PrimitiveComponent.delete`）和旧短导线（`sch_PrimitiveWire.delete`；或在 Source API 中使用 `sch_SourcePrimitiveWire.removePinWires`），否则画布上会残留悬空孤儿标签引发短路或 ERC 报错。
5. **遍历工程列表坑点**：
   - `eda.dmt_Project.getAllProjectsUuid()` 无参调用并不能全局枚举所有工程；需先 `dmt_Team.getAllTeamsInfo()` 遍历团队与 `dmt_Folder.getAllFoldersUuid(team.uuid)`。
6. **长耗时 PCB 自动布线超时**：
   - `eda.pcb_Document.autoRouting()` 是同步阻塞调用且内部有固定 900 秒上限，`--timeout` 无法突破；超大型板布线应改用异步任务模型 `pcb_Document.startAutoRouting` + 轮询 `getAutoJobStatus`。

---

## 4. 扩展插件（`.eext`）开发额外沙箱约束

仅当用户明确要求开发嘉立创 EDA 扩展插件（而非普通工程自动化）时遵守：
- **主进程禁用浏览器原生 DOM / 弹窗 / 存储 API**：严禁调 `alert()`、`confirm()`、`window.open()`、`localStorage` 或直接操作宿主 DOM；必须改用 `eda.sys_Dialog.*`、`eda.sys_Message.showToastMessage()`、`eda.sys_Storage.setExtensionUserConfig()`、`eda.sys_Window.open()` 及 `eda.sys_IFrame.openIFrame()`。
- **IFrame 内直接访问全局 `eda`**：在 `sys_IFrame.openIFrame()` 打开的 HTML 页面中，系统已自动注入 `eda` 对象，**直接调用 `await eda.xxx` 即可，严禁写 `window.parent.eda`**（跨域隔离下访问 `window.parent` 会失败）。
