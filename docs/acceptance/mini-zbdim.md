# MINI-ZBDIM（调光开关）真机验收对照表

型号 MINI-ZBDIM · quirk `sonoff_mini_zbdim` · 真机验证状态：**未验证 / not verified**

## 前置条件

- 强电调光器，安装需持证电工；配对步骤看设备说明书（知识库此型号只有脚本、无说明）。
- 使用说明来源：本表使用部分由 quirk 实体推导。
- 校准需要接上真实可调光源。

## 配对后设备页应出现的实体

| # | 实体（界面名） | 操作 | 应看到 |
| --- | --- | --- | --- |
| 1 | Current / Voltage / Power（传感器×3） | 接灯读值 | 私有簇上报的电参量 |
| 2 | Delayed power on state + time | 断电再上电 | 按设定延时恢复 |
| 3 | **Start calibrate（按钮）** | 接好灯后按下 | 状态 → Calibrating，进度递增，完成 → Calibrated |
| 4 | **Stop calibrate（按钮）** | 校准中按下 | 校准中止 |
| 5 | Calibration status（传感器） | 读值 | UnCalibrate/Calibrating/CalibrationFailed/Calibrated |
| 6 | Calibration progress（传感器） | 校准中读值 | 百分比进度 |
| 7 | External trigger mode（选择） | Edge/Pulse/Double_pulse/Triple_pulse | 外接开关行为随之变化 |
| 8 | Min/Max brightness threshold（数字×2） | 设上下亮度限 | 调光范围被夹在阈值内 |
| 9 | Transition time（数字，0–5 秒） | 改渐变时间 | 亮度变化带渐变 |
| 10 | Dimming light rate（选择 X1–X5） | 换速率 | 调光跟随速度变化 |
| 11 | Level For Calibration（数字） | 设校准用电平 | 下次校准在此电平进行 |

灯光实体（亮度）为标准实体。注意：已校准但关闭的灯上报亮度 0–2，quirk 会夹到 2——不应显示成 1% 微亮。

## 与 Z2M 的已知差异（第一版不改）

Owner 2026-12-15 决定：**第一版完全复用知识库原脚本**。以下与 Z2M（release 26.89.0）的分歧保持原样，真机逐条试出"哪边是对的"后，结果记到 `docs/handoff/results/` 下对应设备的文件（作为接手后迭代的依据）。完整差异清单见仓库里的 `docs/handoff/known-issues.md`。

| # | 差异 | 真机怎么判 | 判了记哪 |
| --- | --- | --- | --- |
| 1 | **校准启动/停止标记**：包/原件经 0x001D 写 3 字节 [01,01,01]/[01,01,02]；Z2M 写 4 字节 [03,01,01,0X]（sonoff.ts 10055-10062，多一个 0x03 前缀，疑 TLV 头） | 按 Start calibrate：状态进 Calibrating = 3 字节可行；无反应 → 需 4 字节（接手后改） | `docs/handoff/results/` 对应设备文件 |
| 2 | 亮度上报钳制（≤2 夹到 2）为包独有（原件对"已校准但关灯"0-2 上报的处理）；Z2M 无此处理 | 关灯后灯光实体是否残留 1% | `docs/handoff/results/` 对应设备文件 |
| 3 | Z2M 有、包没有的功能：inching 点动（10039） | 不阻塞验收 | — |

## 需真机确认的点

- 校准全流程（Calibrating → progress → Calibrated/CalibrationFailed）。
- 亮度 0–2 上报被夹到 2 的表现（关灯后灯光实体不残留 1%）。
