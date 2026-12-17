# MINI-ZB1 家族（MINI-ZB1GSP / MINI-ZB1GS / MINI-ZB1GP）真机验收对照表

quirk `sonoff_mini_zb1`（一个模块三个型号）· 真机验证状态：**未验证 / not verified**

## 前置条件

- 强电设备，安装需持证电工；配对步骤看设备说明书（知识库此家族只有脚本、无说明）。
- 使用说明书来源：本表使用部分由 quirk 实体推导。
- 型号差异：**1GSP**=继电器+外部开关+全计量+电气保护；**1GS**=继电器+外部开关（无计量）；**1GP**=干接点（无外部触发实体，标准 OnOff 实体被移除，继电器由外接开关驱动）。

## 配对后设备页应出现的实体

### 三型号共有

| # | 实体（界面名） | 操作 | 应看到 |
| --- | --- | --- | --- |
| 1 | Network LED（开关） | 切换 | 设备状态灯亮/灭 |
| 2 | Turbo mode（开关） | 切换 | **Zigbee 无线发射功率**：关=9 dBm、开=20 dBm（增强信号覆盖，不是继电器设置） |
| 3 | （1GSP/1GS）Delayed power on state + time | 断电再上电 | 按设定延时后恢复继电器状态 |
| 4 | （1GSP/1GS）External trigger mode（选择） | 换 Edge/Pulse/follow 模式 | 外接开关行为随之变化 |
| 5 | （1GSP/1GS）Detach relay（开关） | 打开 | 外接开关只报动作，继电器由 HA 驱动 |
| 6 | 设备触发器（自动化里） | 外接开关单击/双击/长按/开/关 | 自动化触发 Single Click / Double Click / Long Press / on / off |

### 1GSP / 1GP（计量 + 保护）

| # | 实体（界面名） | 操作 | 应看到 |
| --- | --- | --- | --- |
| 7 | Current / Voltage / Power / Voltage frequency（传感器×4） | 接负载读值 | 与实际负载一致的电参量 |
| 8 | Daily/Monthly forward、Daily/Monthly reverse、Total forward/reverse energy（传感器×6，kWh） | 读值；进能源面板 | 正/反向电能计数累加 |
| 9 | Total run time / Daily run time（传感器×2） | 读值 | 运行时长计数 |
| 10 | Overcurrent monitoring threshold（数字） | 设阈值（mA） | 超流时继电器断开 |
| 11 | Overload monitoring（数字） | 设功率阈值（mW） | 超功率时断开 |
| 12 | Overvoltage / Undervoltage monitoring threshold + enabled | 设阈值+开关 | 电压越界时断开 |
| 13 | （仅 1GSP）Protection external switch restore / Protection auto recover（开关） | 配置恢复方式 | 故障清除后按配置恢复 |
| 14 | ZHA 事件 | 触发故障 | 事件 `Electrical_Status Overheat`/`Overload`/`Overload And Overheat`/`Normal` |

## 与 Z2M 的已知差异（第一版不改）

Owner 2026-12-15 决定：**第一版完全复用知识库原脚本**。以下与 Z2M（release 26.89.0）的分歧保持原样，真机逐条试出"哪边是对的"后，结果记到 `docs/handoff/results/` 下对应设备的文件（作为接手后迭代的依据）。完整差异清单见仓库里的 `docs/handoff/known-issues.md`。

| # | 差异 | 真机怎么判 | 判了记哪 |
| --- | --- | --- | --- |
| 1 | **功率解码**（1GSP/1GP）：包按**补码有符号**解码 0x7006（原件新版脚本的修复项），Z2M 按无符号 `value/1000`（sonoff.ts 9114-9124）——出口/反向功率为负时 Z2M 会读成 ~4.29e6 W，**包大概率正确** | 接太阳能/可回馈负载看反向功率：显示为负 = 包对（Z2M 疑缺陷，接手后向上游提）；天文数字 = 再核 | `docs/handoff/results/` 对应设备文件 |
| 2 | Z2M 在继电器 OFF 时强制 power=0（9121-9124，注释"关后仍在上报"）；包不做 | 关继电器看功率实体：残留小值或 0 | `docs/handoff/results/` 对应设备文件 |
| 3 | Z2M 有、包没有的功能：`energy_yesterday`（0x700B）、**inching 点动**（11091）、计量通信错误事件（fault bit1） | 不阻塞验收；接手后按需补 | — |
| 4 | 故障事件：包解 0x07020000/1/4/5（正常/过热/过载/过载+过热），Z2M 另解 bit1=计量通信错误（7100-7130） | 触发一次过载看事件文本 | `docs/handoff/results/` 对应设备文件 |

## 需真机确认的点

- 1GP 无标准 on/off 实体：确认外接开关直接驱动继电器。
- 故障事件（过载/过压）实际触发与 `Electrical_Status` 事件文本。
- Detach 模式下外接开关动作触发器的五种事件。
