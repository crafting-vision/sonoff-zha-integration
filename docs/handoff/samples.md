# samples.md：样机清单

21 个设备型号按 P0 / P1 / P2 三档列在下面（档位是"必须程度"：P0 必须有，
P1 建议优先，P2 有最好）。到 2026-12-17 为止样机还没有到位（申请进度问
项目负责人）；这里同时也是收样机时照着点货的清单。每台型号对应一份真机验收
清单（仓库顶层 `docs/acceptance/` 下，16 份）——真机操作
时以验收清单为主、本文件为索引。

## P0：必须有

| 型号 | 名称 | 数量 | 验收清单 | 用途 |
| --- | --- | --- | --- | --- |
| SNZB-02DR2 | AirGuard TH（温湿度传感器，带屏） | 2（1 台演示 + 1 台备用） | `../acceptance/snzb-02dr2.md` | 主角：实体最全、差异点可看（远程读数）；备用机防现场配对失败 |
| （任意温湿度传感器） | 任意品牌 | 1 | —（作为外部读数来源用） | 演示/验证"02DR2 屏幕显示外部传感器读数"，哪个牌子都行 |

## P1：建议优先（P0 之外风险最集中的 6 台）

| 型号 | 名称 | 验收清单 | 为什么优先 |
| --- | --- | --- | --- |
| SWV-ZF2U 或 SWV-ZF2E（双通道水阀 Hydro DUO） | 双通道浇水水阀 | `../acceptance/hydro-duo.md` | 与 Z2M 的 13 处差异里 6 处在 Hydro 水阀家族（见 `known-issues.md` 第 1–5、13 条），必须真机定对错 |
| SNZB-06P24 | 24G 毫米波存在传感器 | `../acceptance/snzb-06p24.md` | 知识库脚本是旧式写法，并入时整份做过结构性翻译，重点回归 |
| BASIC-ZB1GSP | 智能插座（带计量） | `../acceptance/basic-zb1gsp.md` | 上报配置那一段做过"能在当前 HA 加载"的最小适配重写 |
| SNZB-02UL | 墨水屏温湿度传感器 | `../acceptance/snzb-02ul.md` | 带两份蓝图、有天气应答和远程读数，验证点最多之一 |
| TP-WGZBA | 温控器（Thermostat Core） | `../acceptance/tp-wgzba.md` | 适配脚本最大（约 3000 行），差异点第 6、7 条在它身上 |
| S61SZBTPB | 智能插座 | `../acceptance/s61szbtpb.md` | 插座类代表，和 BASIC 同族逻辑 |

P1 补充：水阀如果有**上报型号为 SWV-ZF2 的旧批次**（Z2M 里双通道水阀的 modelID
就是 SWV-ZF2），也带一台——正好验证包对这 3 个旧型号名的识别（见下文"24 和 21"）。

## P2：其余（配对成功、实体齐全即可）

| 型号 | 名称 | 验收清单 |
| --- | --- | --- |
| SNZB-02B | AirGuard TH Lite（温湿度传感器） | `../acceptance/snzb-02b.md` |
| SNZB-02M | AirGuard TH Pressure（温湿度气压传感器） | `../acceptance/snzb-02m.md` |
| SNZB-03PR2 | 人感传感器 | `../acceptance/snzb-03pr2.md` |
| SNZB-04PR2 | SenseGuard DW Gen2（门磁） | `../acceptance/snzb-04pr2.md` |
| SNZB-09P | SenseGuard 室内警报器 | `../acceptance/snzb-09p.md` |
| MINI-ZB1GSP / MINI-ZB1GS / MINI-ZB1GP | 智能继电器家族（计量版/普通版/干接点版） | `../acceptance/mini-zb1-family.md` |
| MINI-ZBDIM | 调光开关 | `../acceptance/mini-zbdim.md` |
| SWV-ZFU 或 SWV-ZFE | 单通道水阀（Hydro ONE，带流量计） | `../acceptance/hydro-one.md` |
| SWV-ZNU 或 SWV-ZNE | 单通道水阀（Hydro ONE Lite，无流量计） | `../acceptance/hydro-one-lite.md` |

P2 规则（项目负责人定的）：**同系列的带一台即可**。但注意：

- MINI-ZB1 三台共用一份适配脚本，想用最少的台数盖住最多的代码，优先带
  **1GSP（计量版）**：它多出电流/电压/功率/电能和保护阈值那一大块；有余力再带
  **1GP（干接点版）**：它没有标准开关簇，走的又是另一条特殊路径。
- 水阀的"或"（ZFU 或 ZFE、ZNU 或 ZNE）指两个型号名同一台硬件，带上其中一个
  就能验对应那条注册入口；真机验收时把设备实际上报的型号记进结果文件。

## 21 个设备型号总表（收货点货用）

| # | 型号 | 名称 | 档 | 验收清单 |
| --- | --- | --- | --- | --- |
| 1 | SNZB-02DR2 | AirGuard TH | P0 | `../acceptance/snzb-02dr2.md` |
| 2 | SNZB-02B | AirGuard TH Lite | P2 | `../acceptance/snzb-02b.md` |
| 3 | SNZB-02M | AirGuard TH Pressure | P2 | `../acceptance/snzb-02m.md` |
| 4 | SNZB-02UL | 墨水屏温湿度传感器 | P1 | `../acceptance/snzb-02ul.md` |
| 5 | SNZB-03PR2 | 人感传感器 | P2 | `../acceptance/snzb-03pr2.md` |
| 6 | SNZB-04PR2 | SenseGuard DW Gen2 | P2 | `../acceptance/snzb-04pr2.md` |
| 7 | SNZB-06P24 | 24G 毫米波存在传感器 | P1 | `../acceptance/snzb-06p24.md` |
| 8 | SNZB-09P | SenseGuard 室内警报器 | P2 | `../acceptance/snzb-09p.md` |
| 9 | MINI-ZB1GSP | 智能继电器（计量版） | P2 | `../acceptance/mini-zb1-family.md` |
| 10 | MINI-ZB1GS | 智能继电器 | P2 | `../acceptance/mini-zb1-family.md` |
| 11 | MINI-ZB1GP | 智能继电器（干接点版） | P2 | `../acceptance/mini-zb1-family.md` |
| 12 | MINI-ZBDIM | 调光开关 | P2 | `../acceptance/mini-zbdim.md` |
| 13 | BASIC-ZB1GSP | 智能插座（带计量） | P1 | `../acceptance/basic-zb1gsp.md` |
| 14 | SWV-ZF2E | 双通道水阀（Hydro DUO） | P1（或 ZF2U） | `../acceptance/hydro-duo.md` |
| 15 | SWV-ZF2U | 双通道水阀（Hydro DUO） | P1（或 ZF2E） | `../acceptance/hydro-duo.md` |
| 16 | SWV-ZFU | 单通道水阀（Hydro ONE） | P2（或 ZFE） | `../acceptance/hydro-one.md` |
| 17 | SWV-ZFE | 单通道水阀（Hydro ONE） | P2（或 ZFU） | `../acceptance/hydro-one.md` |
| 18 | SWV-ZNU | 单通道水阀（Hydro ONE Lite） | P2（或 ZNE） | `../acceptance/hydro-one-lite.md` |
| 19 | SWV-ZNE | 单通道水阀（Hydro ONE Lite） | P2（或 ZNU） | `../acceptance/hydro-one-lite.md` |
| 20 | TP-WGZBA | 温控器（Thermostat Core） | P1 | `../acceptance/tp-wgzba.md` |
| 21 | S61SZBTPB | 智能插座 | P1 | `../acceptance/s61szbtpb.md` |

## 协调器要求

- 型号：SONOFF **ZBDongle-E** 或 **ZBDongle-P** 任一款（两个是不同芯片方案的
  Zigbee USB 协调器，ZHA 都支持）。
- 数量：1 个，**插在跑 Home Assistant 的那台电脑上**（ZHA 要直接占用它）。
- 一个协调器建一个 Zigbee 网络，全部样机配到这同一个网络里。

## 为什么"24 个型号名称"和"21 个设备型号"数字不一样

"列出本包支持的设备"动作返回 `count: 24`，而上面点货是 21 台——两个数都对：

- **24 = 包注册的 Zigbee 型号名（设备配对时上报的 model 字符串）的个数。**
- **21 = 物理设备型号的个数。** 差的 3 个名字全部在双通道水阀上：除了现在的
  两个型号名（SWV-ZF2E、SWV-ZF2U），适配脚本还额外认 3 个名字——
  **SWV-ZF2**（Z2M 里双通道水阀实际上报的 modelID 就是它，旧批次）、
  **SWV-ZN2E、SWV-ZN2U**（知识库脚本声明的两个旧型号名；Z2M 里查无此型号，
  是否真有设备上报，**真机验收时顺带确认**，记进结果文件）。
- 所以 24 − 3 = 21。验收时拿到任何一台水阀，先在设备页把它实际上报的型号记下来，
  对上表确认它落到哪个注册入口。
