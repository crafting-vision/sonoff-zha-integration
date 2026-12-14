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

## 需真机确认的点

- 电流/功率阈值隐藏使能位强制写 1（设阈值即生效）。
- 阈值触发后的恢复方式。
- 故障码 0x0602004 与 Threshold protection 实体的对应。
