# PCB 布局、布线、铺铜与交付验收闭环规范

**核心原则**：AI 作为资深 PCB Layout 工程师做出分区、摆放、回流与布线决策，脚本与客户端仅负责精确执行坐标与验证结果；**本地几何检查通过不等于可投产，最终必须在客户端内完成 `保存 → 重载 → 原生 DRC → 截图复核` 闭环**。

---

## 1. 布局规划准则（单位：`1 mil`，Y 轴向上）

1. **先定结构与刚性约束**：确认板框外形、层数与叠层厚度、结构开孔（镜头、麦克风底部/顶部声孔对位、LED 透光窗）、连接器插拔朝向、弯折区/补强区（FPC）及净空禁布区（2.4 GHz 天线净空区严禁铺铜与走线）。未经用户确认，不擅自更改板框尺寸、层数与安全间距规则。
2. **按功能与频率分区**：
   - **射频区**：紧靠 `ANT` 引脚按芯片原厂参考 Layout 1:1 复刻匹配网络与接地过孔阵列（如 `VSS_PA` 专属回流路径）；**采用 50 Ω 参考匹配参数时，必须先确认四层阻抗控制叠层**（普通 1.6 mm 双面板微带线线宽与寄生参数完全不同，不可盲套四层板匹配值）。
   - **开关电源区**：功率电感、输入电容 `CIN`、输出电容 `COUT` 与芯片引脚构成最小高频开关环路；反馈/配置电阻远离 `LX` 开关节点。
   - **主控与高速/敏感外设区**：每个电源引脚的 `100 nF` / `2.2 µF` 去耦电容必须**紧贴对应引脚放置**，先过电容焊盘再进芯片引脚，严禁只靠远端同名网络共享去耦。

---

## 2. 三种布线路径与铺铜操作

完成器件摆放并通过布局预检（无器件体重叠、无出板框）后，PCB 布线可按任务复杂度三选一：

1. **路径 ①（首选，完全可复现）**：在 `design.json` 的 `pcb.tracks` / `pcb.vias` 中逐段显式指定铜层、线宽、正交/45° 折线路径与过孔，通过 `node <skill-dir>/scripts/build.js --design design.json --dir <proj> --report build.json` 写入并执行本地几何检查。
2. **路径 ②（客户端自动布线）**：运行 `node <skill-dir>/scripts/eda.js route --dir <proj>` 调用客户端内置自动布线并保存（超大板若超 900 秒上限，改用 `eda.js run` 调异步 `startAutoRouting` + `getAutoJobStatus`）。
3. **路径 ③（自定义算法布线脚本）**：编写 JS 脚本（调用 `eda.pcb_PrimitivePad.getAll()` 读取真实焊盘坐标与网络，用 `eda.pcb_PrimitiveLine.create` / `pcb_PrimitiveVia.create` 画铜，注意图层传 `EPCB_LayerId.TOP` 等枚举），经 `node <skill-dir>/scripts/eda.js run --dir <proj> --file route.js --pcb --save` 在无头客户端内执行。

**铺铜与重建填充**：
```bash
# 指定网络、矩形边界（单位 mil）与层号（1=Top, 2=Bottom），自动创建铜皮边框并触发 rebuildCopperRegion
node <skill-dir>/scripts/eda.js pour --dir <proj> --net GND --outline 0,0,2000,1500 --layers 1,2
```

---

## 3. 本地检查 vs 客户端复核边界（严禁越界声称）

| 本地离线脚本可证明（有本地工具证据） | 必须在客户端内复核（本地脚本无法证明） |
| --- | --- |
| 网表一致性：设计 ↔ 原理图 ↔ PCB 逐脚核对（`netlist.js --audit`、`netcheck.js`） | 实际铺铜填充结果、死铜孤岛与热焊盘连接质量 |
| AABB 近似间距/线宽/钻孔/环宽/出板框/器件重叠/丝印压焊盘（`drc.js` D001–D014） | **客户端原生完整 DRC**（`eda.pcb_Drc.check(true, true, false)`，含差分、阻抗、底面镜像焊盘精确间距與制板厂公差） |
| 过孔跨层连通性、基础极性与分压设计意图（`intent.js`） | 参考平面分割与高频回流路径连续性、3D 外壳装配干涉 |

**已知本地脚本限制（交付时须心中有数）**：离线 `build.js` 的 `pcb.place` 默认仅摆顶层（底层器件需经客户端翻转且底面焊盘精确 DRC 以客户端为准），`pcb.tracks` 仅支持折线（不含圆弧与泪滴）。

---

## 4. 交付前强制验收闭环

任何原理图或 PCB 修改在宣布完成前，必须按顺序收集客观证据：

1. **源码格式校验**：对所有变更的 `.esch2` / `.epcb2` 运行 `"<CLI>" format validate --file <path>`（确认嵌套 `value.ok === true` 且 `error === 0`）或 `node <skill-dir>/scripts/validate-source.js <path> --json`。
2. **网表与连通性对账**：
   - 原理图：运行 `python3 <skill-dir>/scripts/sch_audit.py`（有汇总页与生产多页时必加 `--compare`），确认 0 重叠冲突、0 漏接、0 跨图差异；
   - 原理图 ↔ PCB：确认所有封装已更新同步、0 残留飞线（Ratlines）。
3. **客户端原生 DRC 与截图目视巡检**：
   - 原理图 DRC：`node <skill-dir>/scripts/eda.js sch-drc --dir <proj>`；
   - PCB DRC：在客户端会话中执行 `await eda.pcb_Drc.check(true, true, false)`，必须返回布尔 `true`；
   - 导出渲染图：`node <skill-dir>/scripts/eda.js screenshot --dir <proj> --out <tmp_dir> --doc sch`（及 `--doc pcb`），读取导出的 PNG 检查是否存在文字重叠、丝印压焊盘、导线穿框或异常走线。
4. **如实报告**：向用户清晰汇报客户端版本、实际执行的验证项与产出文件路径；因环境原因未执行的检查项必须如实声明，绝不把离线检查通过冒充为已完成客户端 DRC 或硬件投产审核。
