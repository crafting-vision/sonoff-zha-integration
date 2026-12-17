# SNZB-02DR2（AirGuard TH）真机验收对照表

型号 SNZB-02DR2 · quirk `sonoff_snzb02dr2` · 真机验证状态：**未验证 / not verified**

## 前置条件

- 固件 ≥ **1.0.5**（设备页显示 `Firmware: 0x00001005`）——远程读数需要；过低先升级。
- 电池设备会休眠：**每次写配置前先按背面按键唤醒**；写了没反应就再唤醒重试。
- 远程读数需要另一只温度（或湿度）传感器作来源，任意品牌均可。

## 配对

按官方说明：设备加入 ZHA（配对步骤见设备说明书）；配对后打开设备页。

## 配对后设备页应出现的实体

ZHA 标准实体：本地温度、湿度、电量传感器。

| # | 包新增实体（界面名） | 怎么操作 | 应看到 |
| --- | --- | --- | --- |
| 1 | Comfort temperature min/max（数字×2） | 改舒适下/上限 | LCD 舒适带更新，超限项闪烁 |
| 2 | Comfort humidity min/max（数字×2） | 同上（湿度） | 同上 |
| 3 | Display unit（选择） | 切 Celsius/Fahrenheit | LCD 单位切换 |
| 4 | Temperature offset / Humidity offset（数字×2） | 写入校准偏移 | 本地温湿度读数随之偏移 |
| 5 | Reset min/max records（按钮） | 按一下 | 日最高/最低记录清零 |
| 6 | **Enable remote sensor readings（开关）** | 打开（唤醒设备） | 开关保持开，远程读数功能生效 |
| 7 | Remote temperature/humidity (slot 1)（传感器×2） | 见下方蓝图流程 | 显示来源传感器的读数，LCD 同步显示 |
| 8 | Remote temperature/humidity (slot 2)（传感器×2） | 同上（选 Slot 2） | 同上 |
| 9 | Configuration reminder（传感器） | 读值 | 固定提示"Briefly press the device button to wake it before configuring." |

## 蓝图流程（"Sync Remote Sensor to SNZB-02DR2"，包内自动安装）

1. 设置 → 自动化与场景 → 自动化 → 创建自动化 → 选 **Sync Remote Sensor to SNZB-02DR2**。
2. 填：目标 02DR2 设备；外部温度传感器（必填）；外部湿度传感器（可空）；Remote slot = Slot 1/2。
3. 保存 → ⋮ 菜单 **Run actions** 跑一次。
4. 设备页打开 **Enable remote sensor readings**，按键唤醒设备。

**应看到**：来源传感器下一次上报后，设备页远程槽位和 LCD 都显示外部读数（不是立即推送——等来源的下一次上报）。

## 与 Z2M 的已知差异（第一版不改）

Owner 2026-12-15 决定：**第一版完全复用知识库原脚本**。以下与 Z2M（release 26.89.0）的分歧保持原样，真机逐条试出"哪边是对的"后，结果记到 `docs/handoff/results/` 下对应设备的文件（作为接手后迭代的依据）。完整差异清单见仓库里的 `docs/handoff/known-issues.md`。

| # | 差异 | 真机怎么判 | 判了记哪 |
| --- | --- | --- | --- |
| 1 | **远程读数走不同的线**：包/原件用 0x601E 数组+双槽位（蓝图写虚拟属性）；Z2M 用平面属性 0x600D（外温）/0x6018（外湿，需固件 ≥1.0.4）+0x600E 选择（sonoff.ts 7727-7762） | 走包内蓝图流程配一路外部温度：LCD 与实体都显示 = 包的线在真机上有效；不显示 → 试 Z2M 的 0x600D/0x6018 路线 | `docs/handoff/results/` 对应设备文件 |
| 2 | Z2M 对外湿有"固件 ≥1.0.4"分支，包按槽位机制无此分支 | 远程湿度在低固件上的表现（若固件 ≥1.0.5 则本条不触发） | `docs/handoff/results/` 对应设备文件 + 记固件号 |

## 需真机确认的点

- 远程读数在固件 1.0.5 下一次配置成功；唤醒-写入-生效的实际时延。
- LCD 舒适带/单位切换的实际显示效果。
