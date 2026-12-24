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
| 10 | **External temperature source（选择，本集成原生功能）** | 打开 `Remote sensor source` 后出现 | 见下方原生流程 C |

## 蓝图流程 A — 远程读数（"Sync Remote Sources to SNZB-02UL"）

1. 设置 → 自动化与场景 → 自动化 → 创建自动化 → 选 **Sync Remote Sources to SNZB-02UL**。
2. 填：目标 SNZB-02UL；外部温度传感器（**必填**）；外部湿度/气压（可选）。
3. 保存。来源每次变化（及 HA 启动时）自动转发；**应看到**来源下一次上报后设备页 + E-ink 更新。

## 蓝图流程 B — 天气显示（"Weather Response → SNZB-02UL"）

1. 创建自动化 → 选 **Weather Response → SNZB-02UL (ZHA / Zigbee2MQTT)**。
2. 填：目标 SNZB-02UL；weather 实体。
3. 保存。**应看到**：设备发起天气请求时 E-ink 天气显示更新（无需设备侧开关）。

## 原生流程 C — 外部温度同步（不用蓝图）

包自带的功能，只做温度（湿度/气压仍走蓝图流程 A）：

1. 打开设备上的 `Remote sensor source` 开关。
2. **应看到**：设备页出现 **External temperature source（外部温度来源）** 下拉实体。
3. 在里面选一只别的设备的温度传感器（°C/°F/K 自动换算；本设备自己的传感器不出现在选项里）。
4. **应看到**：选完立刻下发一次，之后来源每次变化和每 15 分钟再下发；Remote temperature data 与 E-ink 温度更新（电池设备休眠时可能要按键唤醒后才更新，失败会记日志并自动重试）。
5. 关掉 `Remote sensor source`：**应看到**该下拉实体被移除；重新打开又出现。
6. 越界值（< −20 °C 或 > 60 °C）应被钳到窗口内后下发；写入落到 0xFC11/0xFFF1（endpoint 1，百分度），与蓝图写的是同一个属性——两者同时启用会重复推送，验收时只开一个。

## 与 Z2M 的已知差异（第一版不改）

Owner 2026-12-15 决定：**第一版完全复用知识库原脚本**。以下与 Z2M（release 26.89.0）的分歧保持原样，真机逐条试出"哪边是对的"后，结果记到 `docs/handoff/results/` 下对应设备的文件（作为接手后迭代的依据）。完整差异清单见仓库里的 `docs/handoff/known-issues.md`。

| # | 差异 | 真机怎么判 | 判了记哪 |
| --- | --- | --- | --- |
| 1 | **远程传感器条目 sensorId 字节**：包/原件=0x01，上游 Z2M=0x00（【上游 master】remoteSensorData，注释 "SensorId (default 0)"） | 蓝图转发一路温度：E-ink 显示 = 0x01 可行；不显示 → 试 0x00 | `docs/handoff/results/` 对应设备文件 |
| 2 | **关闭远程源**：包只发温度条目的解绑，Z2M 对温/湿/压三条目全发 state=0（4821-4830【上游】） | 关掉 Remote sensor source：三路都消失 = 只解绑温度也够；湿/压残留 = 需全解绑 | `docs/handoff/results/` 对应设备文件 |
| 3 | **天气应答厂商码**：包发命令 0x14 应答不带厂商码，上游 Z2M 带 0x1286（4900-4906【上游】） | 蓝图应答后 E-ink 天气更新 = 裸发可行；永远不更新 → 加厂商码 | `docs/handoff/results/` 对应设备文件 |
| 4 | Z2M【上游】有"periodic_weather_updates"（写经纬度、4 小时一更），包为问答式（蓝图应答），无此功能 | 不阻塞验收；接手后按需补 | — |
| 5 | 计算值系数/单位同 02B | 同 02B 做法 | `docs/handoff/results/` 对应设备文件 |

## 需真机确认的点

- 设备天气请求 → E-ink 更新的实际时延与频率。
- 远程三路读数在 E-ink 上的显示位置与来源缺失时的表现。
- 原生流程 C 依赖两个注册表事实：ZHA 里设备型号字符串必须是 `SNZB-02UL`（否则不给它建 Select），远程温度属性必须在 endpoint 1（否则写错端点）。在设备页/`zha.device` 信息里核对。
