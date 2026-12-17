# BASIC-ZB1GSP（计量智能插座）真机验收对照表

型号 BASIC-ZB1GSP · quirk `sonoff_basic_zb1gsp` · 真机验证状态：**未验证 / not verified**

## 前置条件

- 强电插座；配对步骤看设备说明书（知识库此型号只有脚本、无说明）。
- 使用说明来源：本表使用部分由 quirk 实体推导。
- 标准实体（on/off 开关、电压/电流/功率、总电能）照常出现。

## 配对后设备页应出现的实体

| # | 实体（界面名） | 操作 | 应看到 |
| --- | --- | --- | --- |
| 1 | Network LED（开关） | 切换 | 插座状态灯亮/灭 |
| 2 | AC current max overload（数字，0.1–32 A） | 设电流阈值 | 超流时插座切断 |
| 3 | AC voltage max overload + enable（数字+开关） | 设电压上限+开关 | 超压时切断 |
| 4 | AC power max overload（数字，10–7680 W） | 设功率阈值 | 超功率时切断 |
| 5 | Threshold protection（二进制传感器） | 触发一次故障 | 变 on，故障清除后回 off |
| 6 | Clear energy consumption（按钮） | 按一下 | 设备侧电能计数清零 |
| 7 | Daily/Monthly forward、Daily/Monthly reverse、Total reverse energy（传感器×5，kWh） | 读值 | 电能计数随负载累加 |

## 与 Z2M 的已知差异（第一版不改）

Owner 2026-12-15 决定：**第一版完全复用知识库原脚本**。以下与 Z2M（release 26.89.0）的分歧保持原样，真机逐条试出"哪边是对的"后，结果记到 `docs/handoff/results/` 下对应设备的文件（作为接手后迭代的依据）。完整差异清单见仓库里的 `docs/handoff/known-issues.md`。

| # | 差异 | 真机怎么判 | 判了记哪 |
| --- | --- | --- | --- |
| 1 | 阈值使能开关呈现：Z2M 把电流/电压/功率三个使能（0x700C/0x700E/0x7010）都作为用户开关暴露（sonoff.ts 10858-10905）；包按原件只暴露电压使能，电流/功率使能强制写 1 | 设电流/功率阈值后触发一次：能保护 = 强制写 1 可行 | `docs/handoff/results/` 对应设备文件 |
| 2 | Z2M 有、包没有的功能：`energy_yesterday`（0x700B）、`outlet_control_protect`（0x7007 保护总开关）、readRecord 0x02 历史读取 | 不阻塞验收；接手后按需补 | — |

## 需真机确认的点

- 电流/功率阈值的隐藏使能位被强制写 1（设了阈值即生效）。
- 阈值触发后插座的恢复方式（需手动重新上电/开）。
- 电能计数与标准实体的计数口径。
