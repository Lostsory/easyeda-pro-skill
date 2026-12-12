# 嘉立创 EDA 专业版 · EasyEDA Pro Skill

让支持 Agent Skills 的编程助手读取和修改嘉立创 EDA 专业版工程，检查原理图连通性、核对网表，并通过桌面客户端执行 PCB 设计规则检查（DRC）。

## 安装

准备好 Node.js 和 npx，在目标项目中运行以下命令，按提示选择助手。

```bash
npx skills add Lostsory/easyeda-pro-skill
```

如需在所有项目中使用，在命令末尾加上 `-g`。也可以用 `npx skills find easyeda-pro` 搜索，找到后核对仓库名为 `Lostsory/easyeda-pro-skill`。

## 试一试

安装后打开工程，向助手发送以下任一请求。

- “用 easyeda-pro 只读检查当前工程的 .esch2 文件，列出可能悬空的引脚和对应坐标。”
- “对比总图和分页原理图的网表，按位号列出连接差异。”
- “先探测嘉立创 EDA 客户端，再对当前 PCB 运行 DRC，按严重程度汇总结果。”

离线解析和校验可直接运行。几何网表审计脚本需要 Python 3.8 或更高版本。操作画布、运行客户端 DRC 或导出制造文件需要安装带内置 CLI 的嘉立创 EDA 专业版或 EasyEDA Pro（v4.1.94+）。修改工程前请保存副本。

## 本地验证

克隆本仓库后，从仓库根目录运行以下命令即可离线检查示例图页。

```bash
node skills/easyeda-pro/scripts/validate-source.js skills/easyeda-pro/templates/sheet.esch2 --json
```

[技能入口](skills/easyeda-pro/SKILL.md) · [参考文档](skills/easyeda-pro/references) · [工程与元件模板](skills/easyeda-pro/templates)

本项目由社区维护，整合了嘉立创 EDA 的 CLI、工程格式、API 和原理图扇出等技能与工具。具体命令和 API 以所安装客户端的帮助文档为准。
