# SNZB-02UL（E-ink 温湿度传感器）真机验收对照表

型号 SNZB-02UL · quirk `sonoff_snzb02ul` · 真机验证状态：**未验证 / not verified**

## 前置条件

- **`Remote sensor source` 开关必须打开**，蓝图才会转发远程读数（打开这个开关本身也会触发一次同步）。
- 电池设备会休眠：写配置前先按键唤醒。
- 远程读数需另一只温度传感器（必填），湿度/气压来源可选；天气显示需一个 `weather.*` 实体。
- 配对（官方说明）：拔出电池绝缘片上电；超时按住按键 5 秒重进配对。

## 配对后设备页应出现的实体

ZHA 标准实体：本地温度、湿度、电量传感器。

| # | 包新增实体（界面名） | 怎么操作 | 应看到 |
| --- | --- | --- | --- |
| 1 | **Remote sensor source（开关）** | 打开 | 保持开；远程功能生效 |
| 2 | Remote temperature data（传感器） | 蓝图流程 A | 外部温度值，E-ink 同屏显示 |
| 3 | Remote humidity data（传感器） | 蓝图流程 A（湿度来源可选） | 外部湿度值（未选来源则无值） |
| 4 | Remote pressure data（传感器） | 蓝图流程 A（气压来源可选） | 外部气压值 |
| 5 | Comfort temperature/humidity min/max（数字×4） | 写舒适带 | E-ink 舒适带更新 |
| 6 | Display unit（选择） | 切 °C/°F | 显示单位切换 |
| 7 | Temperature offset / Humidity offset（数字×2） | 写校准偏移 | 本地读数偏移 |
| 8 | Dew Point（传感器） | 读值 | 露点随上报刷新 |
| 9 | VPD（传感器） | 读值 | VPD（hPa）随上报刷新 |

## 蓝图流程 A — 远程读数（"Sync Remote Sources to SNZB-02UL"）

1. 设置 → 自动化与场景 → 自动化 → 创建自动化 → 选 **Sync Remote Sources to SNZB-02UL**。
2. 填：目标 SNZB-02UL；外部温度传感器（**必填**）；外部湿度/气压（可选）。
3. 保存。来源每次变化（及 HA 启动时）自动转发；**应看到**来源下一次上报后设备页 + E-ink 更新。

## 蓝图流程 B — 天气显示（"Weather Response → SNZB-02UL"）

1. 创建自动化 → 选 **Weather Response → SNZB-02UL (ZHA / Zigbee2MQTT)**。
2. 填：目标 SNZB-02UL；weather 实体。
3. 保存。**应看到**：设备发起天气请求时 E-ink 天气显示更新（无需设备侧开关）。

## 需真机确认的点

- 设备天气请求 → E-ink 更新的实际时延与频率。
- 远程三路读数在 E-ink 上的显示位置与来源缺失时的表现。
