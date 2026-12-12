# `.eprj3` 文件夹工程与 `.esch2` / `.epcb2` 记录格式规范

`.eprj3` 是嘉立创 EDA 专业版的文件夹化纯文本工程格式，天然适合 Git 版本控制、Python/Node 脚本精确分析与确定性局部编辑。

> **权威字段核对原则**：在手写或脚本生成任何陌生的记录类型前，先通过本机客户端 `"<CLI>" doc format --search <kw>` → `"<CLI>" doc format --class-name <Type>` 查询当前客户端版本的权威字段列表与 `required` 属性。

---

## 1. `.eprj3` 目录结构

```text
MyProject/                          # 工程根目录（目录名 = 工程名）
├── MyProject.eprj3                 # 工程索引与元数据 JSON（schematics / sheets / pcbs / boards UUID 映射）
├── sch/
│   └── <SchematicName>/
│       ├── <SheetTitle>.esch2      # 原理图图页记录流（内嵌引用的 SYMBOL / DEVICE / FOOTPRINT / BLOB + SCH_PAGE）
│       ├── <SchematicName>.ecfg    # 该原理图的设计规则与 ERC 配置
│       └── <SchematicName>.evar    # 装配变量（Assembly Variant）数据
├── pcb/
│   └── <PcbTitle>.epcb2            # PCB 记录流
└── panel/
    └── <PanelTitle>.epan2          # 拼板面板记录流
```

- 没有独立的工程库文件：被已放置元件引用的 `SYMBOL`、`DEVICE`、`FOOTPRINT` 作为前置 `DOCHEAD` 文档段内嵌在引用它们的 `.esch2` / `.epcb2` 文件头部；**未关联到任何已放置元件的游离库段在导入时会被忽略**。
- 当一个工程内同时存在生产多页原理图（如 `sch/Schematic1/P1–P4.esch2`，绑定了 `board`）和独立单页总览（如 `sch/单页原理图总览/A3总览.esch2`，`board: ""`）时：**PCB 更新与 BOM 导出以绑定 `board` 的生产原理图为准；任何电路修改必须双图同步并运行 `sch_audit.py --compare` 校验一致**。

---

## 2. 按行记录语法与最终一致性规则

`.esch2`、`.epcb2`、`.epan2`、`.ecfg` 中的每一行是一条原子记录：

```text
{"type":"<TYPE>","ticket":<N>,"id":"<ID>"}||{<载荷 JSON>}|
```

1. **行分隔符**：`||` 分隔外层头与内层载荷；每行末尾以 `|` + `LF (\n)` 结束（文件最后一行可省略末尾 `|`，严禁使用未转义的多行载荷，推荐统一使用 `LF` 行尾）。
2. **外层头字段**：
   - `DOCHEAD` 行**没有 `id` 字段**，仅有 `{"type":"DOCHEAD","ticket":1}||{docType, client, uuid, updateTime, version,...}|`，标志一个逻辑文档段的开始。`client` 与 `uuid` 均为 **16 位小写十六进制字符串**。
   - 单例记录（`META`、`CANVAS`、`PREFERENCE`、`ACTIVE_LAYER`）的 `id` 直接等于其 `type` 名；普通图元的 `id` 为 16 位十六进制字符串（或 `e123` 形式局部 ID）。
   - **只有含画布的文档类型才有 `CANVAS` 行**（`SCH_PAGE`、`SYMBOL`、`SIMULATION`、`PCB`、`FOOTPRINT`、`PANEL`、`PANEL_LIB`）；`DEVICE`、`SCH`、`BOARD`、`CONFIG`、`BLOB`、`FONT` **没有 `CANVAS` 行**，切勿强塞。
3. **追加日志与最终一致性判优（同一文档段内同一 `id` 出现多行时）**：
   - 判优键为 `文档段 + id`（`type` 不参与比较）；
   - `ticket` 不同 → **`ticket` 更大的那一行生效**；
   - `ticket` 相同 → 比较 `DOCHEAD.client`，**字典序更大的那一行生效**。
4. **三种删除语义（严禁混用！）**：
   - **删除普通图元 / 属性**：保留外层头（递增 `ticket`），将 `||` 之后的载荷置为空 —— `{"type":"WIRE","ticket":999,"id":"abcd..."}|||`（或在静态重写文件时直接连同其子记录一并干净移除）。
   - **删除整个逻辑文档段**：追加 `{"type":"DELETE_DOC","ticket":N}||{"isDelete":true}|`（写空串会被判定为“未删除”导致已删文档复活！）。
   - **`META` 记录绝不可写空载荷**：空载荷解析为 `null` 会导致读取 `title` 崩溃；删文档必须走 `DELETE_DOC`。

---

## 3. 原理图关键图元成组引用关系（修改源码必查）

在 `SCH_PAGE` 文档段中，图元之间通过 ID 严格关联，增删改时必须成套维护，不得留下悬空引用：

- **元件（`COMPONENT` + 子 `ATTR`）**：
  - `COMPONENT` 记录指定 `partId`（对应内嵌 `SYMBOL` 中的 `PART.id`）、坐标 `(x, y)`、`rotation`（`0/90/180/270`）、`isMirror`；
  - 其下挂多条 `parentId = <componentId>` 的 `ATTR` 记录，包括 `Symbol`（Symbol UUID）、`Device`（Device UUID，**生产图必填，不可留空**）、`Designator`（位号，如 `U1`）、`Name`、`Unique ID` 等。
- **未连接引脚标记（`NO_CONNECT`）**：
  - 表现为一条 `ATTR` 记录：`{"parentId": "<componentId>-<pinId>", "key": "NO_CONNECT", "value": "yes", "x": <pinWorldX>, "y": <pinWorldY>, ...}`。
  - **迁移芯片引脚时**：必须同步将旧引脚上的 `NO_CONNECT` 删除（或改绑到释放出的闲置引脚 `<componentId>-<oldPinId>` 并更新 `x, y`），绝对禁止出现“引脚既连了导线又挂着 `NO_CONNECT`”。
- **导线与网络标签（`WIRE` + 子 `LINE` + 子 `ATTR`）**：
  - 一条 `WIRE`（`id = W`）是容器，本身不含坐标；
  - 实际线段由 1 条或多条 `LINE` 记录表达，每条 `LINE` 的 `"lineGroup": W`；
  - 该导线的网络名由 `parentId = W`、`"key": "NET"` 的 `ATTR` 记录表达（`"value": "VDD_3V3"`，`"valueVisible": true` 时在图面 `(x, y)` 处显示为可见网络标签），另配一条 `"key": "Relevance"` 的 `ATTR`。
  - **删除一条 `WIRE` 时，必须同时删除其所有 `lineGroup == W` 的 `LINE` 和 `parentId == W` 的 `ATTR`！**

---

## 4. 源码修改后的强制双重格式校验

任何直接生成或用脚本编辑过的 `.esch2` / `.epcb2` / `.epan2` / `.ecfg` 文件，交付或导入客户端前**必须**跑通以下校验：

```bash
# 1. 客户端官方源码校验器（最权威，注意必须检查嵌套的 value.ok === true 且 value.summary.error === 0）
"<CLI>" format validate --file path/to/sheet.esch2

# 2. 随本 Skill 附带的零依赖离线整文件校验器（无客户端环境或快速批处理兜底）
node <skill-dir>/scripts/validate-source.js path/to/sheet.esch2 --json

# 3. 原理图几何连通性、重叠短路与跨图一致性审计
python3 <skill-dir>/scripts/sch_audit.py path/to/sheet.esch2 [--compare path/to/sch/Schematic1/]
```

（注：对历史存量老工程若报非关键旧字段缺失，可加 `--lenient` 区分存量警告与新增错误，但新写入的记录不得引入任何 `ERROR`。）

---

## 5. 离线工程脚手架与增量脚本速查

本 Skill 的 `scripts/` 目录同时包含完整的 `.eprj3` 离线构建与增量操作脚本（详见各脚本 `--help`）：

- **初始化空工程**：`node <skill-dir>/scripts/init.js --dir <dir> --name <name> [--board-w 4000 --board-h 3000]`
- **预置模板库与临时建库**：`node <skill-dir>/scripts/load-library.js list`、`generate-symbol.js`、`generate-footprint.js`
- **增量添加图元（保留已有布线与布局）**：`add-symbol.js`、`add-wire.js`、`add-netlabel.js`、`add-text.js`、`add-footprint.js`、`add-pcb-shape.js`、`add-region.js`、`set-refdes.js`
- **从 `design.json` 完整构建与本地检查**：
  - 查看真实引脚/焊盘坐标：`node <skill-dir>/scripts/build.js --design design.json --dir <proj> --geometry`
  - 构建并输出全套报告：`node <skill-dir>/scripts/build.js --design design.json --dir <proj> --report build.json`
  - 逐脚网表审计与 ERC/DRC：`node <skill-dir>/scripts/netlist.js --dir <proj> --design design.json --audit`、`erc.js`、`drc.js`、`intent.js`、`lint-layout.js`
