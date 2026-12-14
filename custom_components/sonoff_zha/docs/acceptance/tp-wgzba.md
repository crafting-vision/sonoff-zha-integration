# TP-WGZBA（Thermostat Core 散热器温控器）真机验收对照表

型号 TP-WGZBA · quirk `sonoff_tp_wgzba` · 真机验证状态：**未验证 / not verified**

## 前置条件

- 配对（官方说明）：首次上电自动进配对 3 分钟；重进——切 **Manual 模式**，旋钮逆时针旋到屏显 **"OF"**，按住中键 2 秒至配对图标闪烁。
- 继电器接线类型（heating/boiler 各自常开/常闭）要按实际配置。
- 电池供电，长配置前保持唤醒。

## 配对后设备页应出现的实体

标准实体：温控器（目标温度/加热状态）。设备真实模式 Off/Schedule/Manual 在 HA 温控器上映射为 Off/Heat。

| 组 | 实体 | 操作/应看到 |
| --- | --- | --- |
| 核心 | Device work mode（选择 Off/Schedule/Manual）+ Device work mode state（传感器，含 Temporary_Manual） | 切模式；状态传感器跟随真实模式 |
| 核心 | Child lock / Bluetooth pairing request（开关×2） | 锁按键 / 允许蓝牙配对 |
| 核心 | Local temperature calibration（数字 ±10 °C） | 校准内置温度 |
| 核心 | Frost proof temperature（数字 5–15 °C） | 防冻下限 |
| 远端温度 | External temperature sensor（开关）+ External temperature（数字 0–99.9 °C） | 打开后由自动化写入外部温度作为控制温度 |
| 临时模式 | Override mode（Boost/Timer）+ Override target temperature + Override period（1–1439 分）+ Override apply/exit（按钮）+ Override mode（传感器 Boost/Timer/Idle） | Apply 进入临时模式（Boost 立即、Timer 限时），Exit 退出 |
| 周计划 | Schedule group（Schedule_1/2/3）+ Schedule operating day（星期）+ Schedule period 1–12 time（30 分钟粒度，NULL 收尾）+ temp（5–30 °C）×12 + Schedule apply / fetch（按钮） | 选组→选天→填时段→**Schedule apply** 写入；**fetch** 回读设备存量 |
| 环境 | Radar enable / sensitivity / do not disturb + 起止时间 | 雷达人感与免打扰时段 |
| 环境 | Window opening detection（开关）+ Open window state（传感器 open/closed） | HVAC 开窗检测 |
| 显示 | Display night mode + 起止时间 + active/standby/night standby brightness（0–8） | 夜间降亮 |
| 诊断 | NTC temperature（传感器）+ NTC overheat protection enable + temperature（20–50 °C） | 过热保护（含固件哨兵值解码） |
| 诊断 | Heating low/high threshold（数字×2） | 加热滞回带 |
| 诊断 | Factory reset（按钮） | 恢复出厂 |

被抑制/替换的默认实体：标准 local_temperature_calibration、min/max heat setpoint limit（由包内实体取代）。

## 需真机确认的点

- Off/Schedule/Manual ↔ HA Off/Heat 映射与回读；Temporary_Manual 的出现时机。
- Override Boost/Timer 的实际升温行为与到期回落。
- 周计划 apply 后按计划运行（3 组、逐天 12 时段、NULL 收尾校验）。
- 开窗检测与 HVAC 联动；NTC 过热保护阈值触发的实际断开。
