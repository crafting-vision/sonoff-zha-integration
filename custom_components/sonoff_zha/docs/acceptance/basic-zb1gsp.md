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

## 需真机确认的点

- 电流/功率阈值的隐藏使能位被强制写 1（设了阈值即生效）。
- 阈值触发后插座的恢复方式（需手动重新上电/开）。
- 电能计数与标准实体的计数口径。
