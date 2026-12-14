# SNZB-09P（SenseGuard 室内警笛）真机验收对照表

型号 SNZB-09P · quirk `sonoff_snzb09p` · 真机验证状态：**未验证 / not verified**

## 前置条件

- 电池设备（可选外部供电）：写配置前先唤醒。
- 配对（官方说明）：拔出电池绝缘片，确认设备处于配对模式。
- 说明来源：知识库指南仅含安装步骤，使用部分由 quirk 实体推导。
- 外部供电时电量显示 unknown 是固件行为（电池掩码），不是缺陷。

## 配对后设备页应出现的实体

**注意**：默认 IAS Zone / IAS WD 实体被抑制，不应出现。

| # | 包新增实体（界面名） | 怎么操作 | 应看到 |
| --- | --- | --- | --- |
| 1 | Alarm Sound Enable（开关） | 开/关 | 报警时是否出声 |
| 2 | Alarm Light Enable（开关） | 开/关 | 报警时是否闪光 |
| 3 | Alarm Sound Type（选择） | 换 10 种音色之一 | 下次报警音色变化 |
| 4 | Alarm Volume Level（选择） | LOW/MEDIUM/HIGH/MAX | 音量变化 |
| 5 | Alarm Duration（数字，1–900 秒） | 改时长 | 报警持续时长变化 |
| 6 | **Siren on（开关）** | 打开 | 立即按当前配置鸣响；关（或到时）停止 |
| 7 | External Power（二进制传感器） | 插/拔 USB 供电 | on/off 切换 |
| 8 | Tamper（二进制传感器） | 开外壳 | on；合盖回 off |

## 需真机确认的点

- `Siren on` 开→设备鸣响、到时自动停后 HA 里开关是否同步回 off（设备状态上报同步）。
- 电池/外电切换时电量实体的 unknown 表现。
- 被抑制的 IAS 默认实体确实不再出现。
