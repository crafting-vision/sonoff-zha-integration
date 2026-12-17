# S61SZBTPB（16A 计量智能插座）真机验收对照表

型号 S61SZBTPB · quirk `sonoff_s61szbtpb` · 真机验证状态：**未验证 / not verified**

## 前置条件

- 强电插座；配对步骤看设备说明书（知识库指南只含安装步骤）。
- 使用说明来源：本表使用部分由 quirk 实体推导。
- 标准实体（on/off 开关、电压/电流/功率、电能、固件）照常出现。

## 配对后设备页应出现的实体

| # | 实体（界面名） | 操作 | 应看到 |
| --- | --- | --- | --- |
| 1 | Network LED（开关） | 切换 | 插座状态灯亮/灭 |
| 2 | AC current max overload（数字，0.1–15 A） | 设电流阈值 | 超流切断 |
| 3 | AC voltage max overload + enable（数字+开关） | 设电压上限+开关 | 超压切断 |
| 4 | AC power max overload（数字，10–3600 W） | 设功率阈值 | 超功率切断 |
| 5 | Threshold protection（二进制传感器） | 触发故障 | on；清除后 off |
| 6 | Clear energy consumption（按钮） | 按一下 | 设备侧电能计数清零 |

## 与 Z2M 的已知差异（第一版不改）

Owner 2026-12-15 决定：**第一版完全复用知识库原脚本**。以下与 Z2M（release 26.89.0）的分歧保持原样，真机逐条试出"哪边是对的"后，结果记到 `docs/handoff/results/` 下对应设备的文件（作为接手后迭代的依据）。完整差异清单见仓库里的 `docs/handoff/known-issues.md`。

| # | 差异 | 真机怎么判 | 判了记哪 |
| --- | --- | --- | --- |
| 1 | 阈值使能开关呈现：同 BASIC-ZB1GSP（Z2M 暴露三个使能，sonoff.ts 11830-11900；包只暴露电压使能，其余强制写 1） | 同 BASIC 做法 | `docs/handoff/results/` 对应设备文件 |
| 2 | Z2M 有、包没有的功能：`energy_yesterday`、`outlet_control_protect`、readRecord | 不阻塞验收 | — |

## 需真机确认的点

- 电流/功率阈值隐藏使能位强制写 1（设阈值即生效）。
- 阈值触发后的恢复方式。
- 故障码 0x0602004 与 Threshold protection 实体的对应。
