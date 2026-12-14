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

## 需真机确认的点

- 校准全流程（Calibrating → progress → Calibrated/CalibrationFailed）。
- 亮度 0–2 上报被夹到 2 的表现（关灯后灯光实体不残留 1%）。
