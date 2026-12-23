# upstream-status.md：每个型号在上游的状态

上游指 Home Assistant 自带的适配脚本库（GitHub 上的 zigpy/zha-device-handlers，包名
zha-quirks）。本包的适配脚本也都向上游提过 PR。一个 PR 合入、并且随某个 Home Assistant
版本发出来之后，对应的那台设备就可以从包里移除——下文叫"瘦身"，做法见仓库顶层
README 的 "Replacing a bundled quirk with the upstream one" 一节。

仓库顶层 README 的设备表原来带着"上游状态"一列（里面是 PR 编号）。2026-12-23 起那一列
从 README 里去掉了，PR 编号和状态改记在本文件：团队要查，看这里。

## 每个型号的上游状态

**下表是 2026-12-23 用 gh 逐个核对的结果。** PR 的状态会变：拿这张表做决定之前，先
重新查一遍（GitHub 上 zigpy/zha-device-handlers 的 Pull requests 页面按编号查，或用
gh）。

一共 23 个 PR：22 个开放，1 个关闭、没有合入。

| 型号 | 适配模块 | 开放的 PR | 已关闭、未合入的 PR |
| --- | --- | --- | --- |
| SNZB-02DR2 | `sonoff_snzb02dr2` | #5271 | — |
| SNZB-02B | `sonoff_snzb02b` | #5783、#5340 | #5968（2026-12-22 关闭） |
| SNZB-02M | `sonoff_snzb02m` | #5955、#4263 | — |
| SNZB-02UL | `sonoff_snzb02ul` | #5340 | — |
| SNZB-03PR2 | `sonoff_snzb03pr2` | #4714 | — |
| SNZB-04PR2 | `sonoff_snzb04pr2` | #5690、#5131、#4263 | — |
| SNZB-06P24 | `sonoff_snzb06p24` | #4907 | — |
| SNZB-09P | `sonoff_snzb09p` | #5136 | — |
| MINI-ZB1GSP | `sonoff_mini_zb1` | #5155、#5186 | — |
| MINI-ZB1GS | `sonoff_mini_zb1` | #5155、#5186 | — |
| MINI-ZB1GP | `sonoff_mini_zb1` | #5155、#5186 | — |
| MINI-ZBDIM | `sonoff_mini_zbdim` | #5759、#4492 | — |
| BASIC-ZB1GSP | `sonoff_basic_zb1gsp` | #5033 | — |
| SWV-ZF2E | `sonoff_hydro_duo` | #5110、#5378 | — |
| SWV-ZF2U | `sonoff_hydro_duo` | #5110、#5378 | — |
| SWV-ZF2 | `sonoff_hydro_duo` | #5110、#5378 | — |
| SWV-ZN2E | `sonoff_hydro_duo` | #5110、#5378 | — |
| SWV-ZN2U | `sonoff_hydro_duo` | #5110、#5378 | — |
| SWV-ZFU | `sonoff_hydro_one` | #4927、#5114、#5258 | — |
| SWV-ZFE | `sonoff_hydro_one` | #4927、#5114、#5258 | — |
| SWV-ZNU | `sonoff_hydro_one` | #5114、#5258 | — |
| SWV-ZNE | `sonoff_hydro_one` | #5114、#5258 | — |
| TP-WGZBA | `sonoff_tp_wgzba` | #5201 | — |
| S61SZBTPB | `sonoff_s61szbtpb` | #5298 | — |

### 几点说明

- **SNZB-02DR2**：上游自带的适配已经认这个型号，但只带屏幕舒适设置那一部分（并入时
  的记录：2026-02-25 起，zigpy/zha-device-handlers #4526，写在 `sonoff_snzb02dr2.py`
  的文件头）。本包多出的是远程读数，#5271 就是这一部分的上游版：它开放着，标题是
  "Split SONOFF SNZB-02DR2 into a dedicated quirk with external sensor entities"，
  改动的文件是 `zhaquirks/sonoff/snzb02d.py` 和 `zhaquirks/sonoff/snzb02dr2.py`。
- **SWV-ZN2E、SWV-ZN2U**：这两个型号名确实在 #5110 的改动里——#5110 登记的型号有
  SWV-ZF2、ZF2E、ZF2U、ZN2E、ZN2U，另外还有 ZNE、ZNU。#5378 的改动里没有型号字符串，
  是在已有的基础上加定时浇水。Z2M 里查无这两个型号，它们来自知识库脚本的声明。
- **#5968（SNZB-02B）**：2026-12-22 关闭，没有合入。
- **#4263**：2025-08-14 开的，同时包含 SNZB-02P、SNZB-02M、SNZB-04PR2 三台的脚本。
  并入时脚本文件头里写了它，`device_catalog.py` 里漏了，2026-12-23 补上。
- **同一个 PR 出现在多个型号下面**：#5340（SNZB-02B、SNZB-02UL）、#4263（SNZB-02M、
  SNZB-04PR2）、#5155 和 #5186（MINI-ZB1 三个型号）、#5110 和 #5378（Hydro DUO 五个
  型号）、#5114 和 #5258（Hydro ONE、Hydro ONE Lite）。
- **Hydro ONE Lite**：脚本文件头把 Hydro ONE 和 ONE Lite 四个型号统一写成
  #4927/#5114/#5258。本表按型号分开：ONE Lite 一栏记的是 #5114、#5258。
- **SWV-ZNE、SWV-ZNU**：#5110（Hydro DUO 的 PR）的改动里也登记了这两个型号。本包里
  它们走的是 Hydro ONE Lite 的单通道入口（`sonoff_hydro_one`，只管浇水时长），不在
  双通道的 `sonoff_hydro_duo` 里（裁定写在 `sonoff_hydro_duo.py` 的文件头，测试里有
  断言）。瘦身核对到这两个型号时，上游版和我们版的实体多半不一致，要单独处理
  （见下面第 2、4 步）。
- **和代码的关系**：`custom_components/sonoff_zha/device_catalog.py` 里每个型号的
  `upstream_status` 和本表是同一件事，改了一边就要改另一边。测试会检查：目录里出现的
  PR 编号，本文件里必须有。各适配脚本文件头的说明是并入当时的记录（2026-12-08
  核对），PR 状态变了也不改它；要看现状，以本表为准。

## 瘦身前怎么核对

上游接管了某一台设备之后，从包里移除这台设备的适配脚本之前，按下面四步核对：

1. **哪个 PR 合入了，等 Home Assistant 发版带上它。**
2. **移除之前先核对上游版和我们版的实体（名字、类型、内部编号）是否一致。**
3. **一致才移除**，同时把 `hacs.json` 的最低 Home Assistant 版本提到带上游版的那个
   版本。
4. **不一致就不移除，或者先出迁移说明。**

两点补充：

- 第 1 步的"发版带上它"：PR 合入不等于用户已经能用，要等某个 Home Assistant 版本
  锁定的适配脚本库（zha-quirks）包含这个 PR。查某个 Home Assistant 版本锁定的是哪个
  zha-quirks 版本，命令见 [setup.md](setup.md) 第 3 节。
- 第 3 步的最低版本：仓库从 2026-12-23 起在 GitHub 上发布 Release（已有 0.3.0、
  0.3.1），商店按 `hacs.json` 里的最低版本拦人，现在是 2026.11.0（见仓库顶层 README
  的 Repository layout 一节）。商店安装和更新的是最新的 Release，读的也是这个
  Release 里的 `hacs.json`，所以主干上提高的最低版本，要随下一个 Release 发出去才
  生效（2026-12-23 按 Home Assistant 2026.11.3 自带的 Marketplace 代码核对的）。
