---
name: easyeda-pro
description: >-
  嘉立创EDA专业版（JLCEDA Pro / EasyEDA Pro）全栈硬件设计与自动化专家：通过客户端内置 CLI（lceda-pro / easyeda-pro）与 .eprj3 纯文本工程读写，完成立创商城器件检索、原理图绘制与引脚扇出、硬件电气审核与跨图网表对比、PCB 布局布线与铺铜、DRC 检查、截图/制造文件导出及扩展插件开发。触发条件：用户提及嘉立创EDA / 立创EDA / EasyEDA / lceda-pro / easyeda-pro / .eprj3 / .esch2 / .epcb2，或要求绘制、修改、审核原理图与 PCB。
---

# EasyEDA Pro / 嘉立创EDA专业版全栈技能

本技能整合了嘉立创 EDA 官方 `easyeda-cli`、`easyeda-eprj3`、`easyeda-api`、`easyeda-format`、`easyeda-schematic-net-fanout` 及硬件工程验收实践，**统一以桌面客户端（v4.1.94+）原生内置 CLI 为唯一桥接底座**（无需启动旧版 `49620` 外部 WebSocket 服务，也无需手动安装 `run-api-gateway.eext` 插件）。

下文所有 `scripts/...`、`references/...`、`templates/...` 路径均相对于本 `SKILL.md` 所在目录（记为 `<skill-dir>`）。

---

## 1. 会话首步：探测本机客户端与桥接状态

在调用客户端前，先运行只读探测（macOS `.app` 默认不在非交互 Shell 的 `PATH` 中，始终使用探测返回的绝对路径或 `eda.js` 封装）：

```bash
# 完整跨平台探测（输出可执行文件绝对路径、发行版 lceda-pro/easyeda-pro、版本号及桥接状态）
bash <skill-dir>/scripts/detect-easyeda-cli.sh --doctor

# 或使用零依赖 Node 工具箱快速探测（已支持 macOS 中文包名 /Applications/嘉立创EDA(专业版).app）
node <skill-dir>/scripts/eda.js doctor
```

- 纯离线任务（如只读解析/审计已有 `.esch2` 文件、运行 `sch_audit.py` 或 `validate-source.js`）无需启动桌面客户端即可直接执行。
- 客户端 API 与记录字段随版本演进：**本机客户端的 `--help`、`doc api`、`doc format` 输出是唯一权威源**；与文档示例冲突时一律以本机输出为准。

---

## 2. 按任务渐进式路由（只加载当前任务所需的参考）

严禁一次性加载全部参考文档，也**严禁裸调无参数的 `doc api` / `doc format`**（单次 >60 KB 会撑爆上下文，必须按 `--search <kw>` → `--class-name <Class>` → `--method-name <m>` 逐级收敛）：

| 当前任务场景 | 必读参考文档 |
| --- | --- |
| 驱动内置 CLI、管理会话、使用 `eda.js`、调用高速 **`SCH_Source*` API** 与等待屏障、渐进式查 `doc` | [references/cli-and-source-api.md](references/cli-and-source-api.md) |
| 在 `invoke` / `eda.js run` 中编写 **`eda.*` 画布 API** 代码、排查坐标/异步修改/枚举报错或开发 `.eext` 插件 | [references/runtime-api-pitfalls.md](references/runtime-api-pitfalls.md) |
| 直接读写或脚本修改 **`.eprj3` / `.esch2` / `.epcb2`** 源码记录、处理 `NO_CONNECT`/导线组删除或跑格式校验 | [references/eprj3-record-format.md](references/eprj3-record-format.md) |
| **新建/修改原理图**（模块化分区框与引脚扇出）或执行**硬件级原理图电气审核** | [references/schematic-design-and-review.md](references/schematic-design-and-review.md) |
| **PCB 布局、布线（三选一路径）、铺铜、阻抗叠层**与交付前 DRC + 截图闭环验收 | [references/pcb-layout-and-drc.md](references/pcb-layout-and-drc.md) |

---

## 3. 核心可执行工具速查

### 3.1 客户端无头操作工具箱（`scripts/eda.js`，自动开关无头会话）

```bash
# 查立创商城器件与官方符号引脚真实几何（坐标、朝向、引脚号/名）
node <skill-dir>/scripts/eda.js search --lcsc C42458750
node <skill-dir>/scripts/eda.js search --q "TPS63900" --limit 10
node <skill-dir>/scripts/eda.js pins --lcsc C42458750

# 导出客户端简化网表、运行原生原理图 DRC、导出原理图/PCB 高清 PNG 截图
node <skill-dir>/scripts/eda.js netlist --dir <project-dir> --out /tmp/netlist.json
node <skill-dir>/scripts/eda.js sch-drc --dir <project-dir>
node <skill-dir>/scripts/eda.js screenshot --dir <project-dir> --out /tmp/shots --doc sch

# PCB 铺铜重建、客户端自动布线、在无头客户端会话内执行自定义异步 JS
node <skill-dir>/scripts/eda.js pour --dir <project-dir> --net GND --outline 0,0,2000,1500 --layers 1,2
node <skill-dir>/scripts/eda.js route --dir <project-dir>
node <skill-dir>/scripts/eda.js run --dir <project-dir> --file /tmp/op.js --args '{"k":"v"}' [--pcb] [--save]
```

### 3.2 原理图几何连通审计与源码格式校验（零依赖离线运行）

```bash
# 离线提取几何网表，检测异名导线共线重叠/T型短路、<10单位极近隐患、悬空脚，并对比汇总页与生产多页一致性
python3 <skill-dir>/scripts/sch_audit.py <sheet_or_dir> [--compare <other_sheet_or_dir>] [--show-netlist]

# 整文件 .esch2 / .epcb2 / .epan2 记录流语法与跨记录引用校验（客户端优先，离线脚本兜底）
"<CLI>" format validate --file <path.esch2>
node <skill-dir>/scripts/validate-source.js <path.esch2> --json
```

### 3.3 `.eprj3` 离线构建与增量编辑脚本

`scripts/` 下还提供 `init.js`、`build.js`（`--geometry` / `--plan` / `--report`）、`netlist.js --audit`、`erc.js`、`drc.js`、`intent.js`、`lint-layout.js`、`add-{symbol,wire,netlabel,text,footprint,pcb-shape,region}.js` 及可见窗口启动器 `open.js`（用法见 [references/eprj3-record-format.md](references/eprj3-record-format.md) 及各脚本 `--help`）。

---

## 4. 六条核心铁律（任何操作前必对表）

1. **单位与 Y 轴方向**：原理图 `1 单位 = 10 mil (0.01 inch)`，PCB `1 单位 = 1 mil`（**相差 10 倍**）；两者 **Y 轴均向上递增**（原理图画矩形 `topLeftY` 为顶边大 Y 值，背景透明必须传 `"none"`）。
2. **Source API 异步屏障**：`SCH_Source*` 写入仅代表入队；读磁盘文件或跨进程交接前必等 `SCH_SourceDocument.waitForPersistReady`，在客户端内导网表或跑 DRC 前必等 `SCH_Document.waitForAllDocsConsistent`。
3. **双层 `ok` 检查与用户会话保护**：`invoke` 顶层 `ok:true` 不代表业务成功，必须检查 `value`（`format validate` 必须看 `value.ok`）；**严禁关闭或中止 `origin: "user"` 的用户窗口**，脚本自建会话用毕必加 `--destroy` 销毁。
4. **成组清理与 `NO_CONNECT` 同步**：删除元件或修改走线时，必须一并清理关联的旧 `WIRE`/`LINE`/`ATTR(NET)` 或旧 NetFlag，防止残留孤儿标签；迁移芯片引脚时同步更新 `{compId}-{pinId}` 上的 `NO_CONNECT` 属性。
5. **生产图与汇总页双图同步**：当工程同时存在绑定 `board` 的多页生产图（如 `Schematic1/P1–P4`）与单页汇总图（如 `A3总览`）时，变更必须两边同步，并用 `sch_audit.py --compare` 确认零差异。
6. **软件 DRC 不替代硬件审核与视觉巡检**：审核或交付前必须结合芯片原厂手册核查内部稳压互连（如 `DECRF↔DECA`）、耐压与直流偏压降额、电池保护、特殊复用脚（`XL1/2`、`NFC1/2`）及可测性，并导出截图目视检查无文字压盖与穿框。
