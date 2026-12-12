# 内置 CLI、工具箱与 Source API 权威指南

适用于嘉立创 EDA 专业版（JLCEDA Pro / `lceda-pro`）及国际版（EasyEDA Pro / `easyeda-pro`）桌面客户端 **v4.1.94+**（基础 CLI 始于 v4.1.70，`SCH_Source*` 始于 v4.1.83，`waitForAllDocsConsistent` 始于 v4.1.118）。

> **唯一权威源原则**：客户端版本持续迭代，任何命令参数、`eda.*` 方法签名及文件字段定义，一律以本机已安装客户端的 `--help`、`doc api`、`doc format` 输出为准。本文件冲突时，**以本机客户端输出为准**。

---

## 1. 环境探测与健康检查（每次会话首步必做）

禁止硬编码客户端路径，也不要假设命令已在 `PATH` 中（macOS `.app` 安装默认不在非交互 Shell 的 `PATH` 里）。

```bash
# 方式 A：完整跨平台探测 + 桥接状态检查（推荐）
bash <skill-dir>/scripts/detect-easyeda-cli.sh --doctor

# 方式 B：Node 工具箱快速探测
node <skill-dir>/scripts/eda.js doctor
```

关键返回字段与处置规则：
- `ok: false`：停止操作，提示用户安装桌面版客户端 v4.1.94+（国内版 `lceda.cn`，国际版 `easyeda.com`），**禁止自行下载安装客户端**。
- `ambiguous: true`：本机同时装有国内版与国际版，向用户确认驱动哪一个，**绝不可混用两个发行版的会话**。
- `doctor.connected: false`：当前无运行中的编辑器窗口。无头批处理可直接由 `eda.js` 或 `open --headless true` 拉起；需在用户可见窗口操作时提示用户启动客户端。
- `doctor.versionMatch: false`：CLI 与运行中编辑器桥接版本不一致，请用户重启客户端。
- 运行模式查询：`"<CLI>" mode query`（返回 `ONLINE` / `HALF_OFFLINE` / `OFFLINE`；仅桌面端支持 CLI，网页版无 CLI）。

---

## 2. 一键客户端工具箱 `scripts/eda.js`（优先调用，免手写样板 JS）

`eda.js` 封装了无头会话打开、等待就绪、执行与自动销毁（`--destroy`），所有命令统一输出 `{ ok, value, error }` JSON 信封：

| 用途 | 命令 | 底层客户端 API |
| --- | --- | --- |
| 环境与桥接探测 | `node <skill-dir>/scripts/eda.js doctor` | `doctor` |
| 按关键词搜系统库器件 | `node <skill-dir>/scripts/eda.js search --q "TPS63900" [--limit 10]` | `lib_Device.search` |
| 按立创商城编号精确查器件 | `node <skill-dir>/scripts/eda.js search --lcsc C1518762` | `lib_Device.searchByProperties` |
| 读取官方符号引脚几何与方向 | `node <skill-dir>/scripts/eda.js pins --lcsc C42458750` | `lib_Symbol.getGeometry` |
| 导出客户端原理图简化 JSON 网表 | `node <skill-dir>/scripts/eda.js netlist --dir <proj> --out netlist.json` | `sch_ManufactureData.getNetlistFile` |
| 运行客户端原生原理图 DRC | `node <skill-dir>/scripts/eda.js sch-drc --dir <proj>` | `sch_Drc.check` |
| 导出全部原理图页或 PCB 截图 | `node <skill-dir>/scripts/eda.js screenshot --dir <proj> --out <dir> [--doc sch\|pcb]` | `sch_ManufactureData.getPngFile` 等 |
| PCB 铺铜并重建填充 | `node <skill-dir>/scripts/eda.js pour --dir <proj> --net GND --outline x1,y1,x2,y2 --layers 1,2` | `pcb_PrimitivePour.create` + `rebuildCopperRegion` |
| PCB 客户端自动布线 | `node <skill-dir>/scripts/eda.js route --dir <proj>` | `pcb_Document.autoRouting` |
| 在无头会话中运行自定义 JS | `node <skill-dir>/scripts/eda.js run --dir <proj> --file op.js [--args '{"k":"v"}'] [--pcb] [--save]` | 任意 `eda.*`（自动注入 `waitReady`/`pagesOf`/`pcbsOf`） |
| 在可见客户端窗口打开工程 | `node <skill-dir>/scripts/open.js --dir <proj>` | 启动 GUI 窗口供人工审阅 |

---

## 3. 原生 CLI 会话与 `invoke` 规范

当需要精细控制现有窗口（例如用户已打开的会话）时，直接使用探测到的 `<CLI>` 二进制：

```bash
"<CLI>" session list
"<CLI>" open --path "/abs/path/MyProj/MyProj.eprj3" --headless true
"<CLI>" invoke --session <sessionId> --args '{"net":"GND"}' --code-file /tmp/op.js
"<CLI>" session close --session <sessionId> --destroy
```

**必守规则**：
1. **保护用户窗口**：`session list` 中 `origin: "user"` 的会话属于用户打开的窗口，**严禁对其执行 `session close`、`session abort` 或 `stop`**；脚本自己通过 `open` 创建的会话（`origin: "cli"`）用完后**必须**带 `--destroy` 关闭，防止残留渲染进程。
2. **用 `--code-file` 替代长 `--code`**：避免 Shell 转义破坏中文/引号或触发命令行长度限制；参数通过 `--args '{"..."}'` 传入，在 JS 内以 `__CLI__.args` 读取。
3. **双层 `ok` 校验**：
   - `invoke` 返回顶层 `ok: true` **仅代表 JS 代码跑完未抛异常，不代表业务成功**；必须检查返回的 `value`，并在业务失败时主动 `throw new Error(...)`。
   - `format validate --file <path>` 返回顶层 `ok: true` 时，`value.ok` 仍可能为 `false`（存在格式错误），必须检查 `value.ok`、`value.summary` 与 `value.problems`。
4. **文件路径写权限边界**：半离线/离线模式下 `eda.sys_FileSystem.*` 仅允许读写 `await eda.sys_FileSystem.getProjectsPaths()` 返回的工程根目录内部；所有传入 JS 的路径一律使用正斜杠 `/`。

---

## 4. 原理图优先使用高速 `SCH_Source*`（Source API）

读写原理图数据时，**优先使用 `SCH_Source*` 而非画布 `SCH_Primitive*`**：它直接操作工程源数据，无需激活对应图页标签、不触发画布渲染，速度快一个数量级；`.eprj3` 工程支持编辑器与磁盘双向自动热同步。

### 4.1 常用 Source 类（用前以 `doc api --class-name <Class>` 核对签名）

| 类名 | 运行时对象 (`eda.*`) | 典型方法 |
| --- | --- | --- |
| `SCH_SourceDocument` | `eda.sch_SourceDocument` | `getPersistState`, `waitForPersistReady` |
| `SCH_SourcePrimitiveComponent` | `eda.sch_SourcePrimitiveComponent` | `add`, `addNetFlag`, `update`, `updateAttribute`, `replace`, `remove`, `removeNetFlag`, `get` |
| `SCH_SourcePrimitiveWire` | `eda.sch_SourcePrimitiveWire` | `add`, `remove`, `removePinWires` |
| `SCH_SourcePrimitiveAttribute` | `eda.sch_SourcePrimitiveAttribute` | `addNetLabel`, `updateNetLabel`, `removeNetLabel`（网络标签在此类，不在 Text 类） |
| `SCH_SourcePin` | `eda.sch_SourcePin` | `getGeometry`（返回含旋转/镜像后的引脚坐标、方向与 `bodyBBox`）, `setNoConnect` |

> **注意**：`PCB_Source*` 与 `DMT_Source*` 目前仍处于 alpha 阶段（部分方法未公开到 help，`PCB_SourceDocument` 不存在）。操作 PCB 图元请优先使用稳定的画布 API `eda.pcb_Primitive*` 或离线 `.epcb2` 构建工具。

### 4.2 寻址三元组与异步等待屏障（极其关键）

Source API 没有“当前激活页”概念，每次调用都必须显式传入 `{ projectId, schematicName, pageName }`，且写入返回仅代表入队，**读取下游结果前必须等待对应屏障**：

```javascript
const projectId = (await eda.dmt_Project.getCurrentProjectInfo()).uuid;
const schematics = await eda.dmt_Schematic.getAllSchematicsInfo();
const identity = {
  projectId,
  schematicName: schematics[0].name,
  pageName: schematics[0].page[0].name
};

const res = await eda.sch_SourcePrimitiveWire.add({
  ...identity,
  line: [[100, 200], [150, 200]],
  net: 'GND'
});
if (!res.ok) throw new Error(`${res.error.code}: ${res.error.message}`);

// 屏障 1：后续要读磁盘 .esch2 文件、切换/关闭会话或交给外部脚本（如 sch_audit.py）时必等
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId });
if (!persisted.ok) throw new Error(`persist: ${persisted.error.code}`);

// 屏障 2：后续要在客户端内导出网表、跑 sch_Drc.check 或区域查询时必等（需原理图编辑器处于激活态）
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
```

**Source 写入几何铁律**：Source 写入是字面精确写入，**不会自动吸附、合并或清理旧图元**。导线必须严格水平或垂直，端点坐标必须与引脚坐标（通过 `SCH_SourcePin.getGeometry()` 获取）精确一致才算电气连通；导线仅仅路过引脚中间而无端点重合不会连接。`properties` 参数中禁止传入 `Symbol`、`Device`、`Footprint`、`Unique ID` 等内部保留键。

---

## 5. 渐进式查询内置文档 `doc`（严禁裸调全量倾倒）

| 命令 | 输出规模 | 规则 |
| --- | --- | --- |
| `"<CLI>" doc api` / `doc format`（无参数） | ~700+ 条目，单行 >60,000 字符 | **严禁直接输出到对话上下文！** |
| `"<CLI>" doc api --search <keyword>` | 最多 50 条匹配摘要（几 KB） | 第 1 步：用英文关键词检索类名或方法名 |
| `"<CLI>" doc api --class-name <Class>` | 单个类的方法列表（1–2 KB） | 第 2 步：查看该类的 `callPath` 与全部方法名 |
| `"<CLI>" doc api --class-name <Class> --method-name <m>` | 单个方法的完整签名、备注与示例 | 第 3 步：写代码前必读目标方法完整签名 |
| `"<CLI>" doc format --search <kw>` → `--class-name <Type>` | 单个格式类型的全部字段及 `required` 约束 | 读写 `.esch2`/`.epcb2` 记录前必查 |

注意：`--search` 与 `--class-name` / `--method-name` 互斥，不可同时传入。
