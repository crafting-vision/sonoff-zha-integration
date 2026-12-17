# SNZB-06P24（24GHz 毫米波存在传感器）真机验收对照表

型号 SNZB-06P24 · quirk `sonoff_snzb06p24` · 真机验证状态：**未验证 / not verified**

## 前置条件

- 市电/USB 供电，随时可写配置。
- 配对（官方说明）：拔出电池/电源绝缘片，确认设备处于配对模式。
- 说明来源：知识库指南仅含安装步骤，使用部分由 quirk 实体推导。

## 配对后设备页应出现的实体

ZHA 标准实体：占用（presence）、光照、电量传感器（默认的占用超时实体被包内实体取代）。

| # | 包新增实体（界面名） | 怎么操作 | 应看到 |
| --- | --- | --- | --- |
| 1 | Occupancy timeout（数字，15–43199 秒） | 改存在保持时长 | 人离开后 occupancy 延迟归零时间变化 |
| 2 | Illumination offset（数字，−1000–1000） | 写光照偏移 | 光照读数偏移 |
| 3 | Radar sensitivity（数字，−6–6） | 调灵敏度 | 误触发/漏检表现变化 |
| 4 | Zone 1 (0m-1m) … Zone 7 (3.5m-4m)（开关×7） | 关掉某距离带 | 该距离带上不再触发 |
| 5 | Start spatial learning（按钮） | 人离开房间后按下 | 状态/倒计时传感器走 IDLE→START→COUNTDOWN→完成 |
| 6 | Spatial learning state（传感器） | 读值 | IDLE/START/COUNTDOWN/TIMEOUT 枚举 |
| 7 | Spatial learning countdown（传感器） | 学习中读值 | 剩余秒数递减 |

## 与 Z2M 的已知差异（第一版不改）

Owner 2026-12-15 决定：**第一版完全复用知识库原脚本**。以下与 Z2M（release 26.89.0）的分歧保持原样，真机逐条试出"哪边是对的"后，结果记到 `docs/handoff/results/` 下对应设备的文件（作为接手后迭代的依据）。完整差异清单见仓库里的 `docs/handoff/known-issues.md`。

| # | 差异 | 真机怎么判 | 判了记哪 |
| --- | --- | --- | --- |
| 1 | 占用超时上限：包 43199 秒（原件），Z2M 65535（sonoff.ts 10995-11000）；下限 15 一致 | 试一个 >43199 的值：接受 = 可放宽；拒绝 = 原样够用 | `docs/handoff/results/` 对应设备文件 |
| 2 | **空间学习命令 0x04 厂商码**：包带 0x1286（原件），Z2M 裸发（1682-1700）；载荷两侧逐字节一致（[0x00, 毫秒时间戳 u64 LE]） | 按 Start spatial learning：状态进 COUNTDOWN = 带码可行；无反应 → 裸发重试 | `docs/handoff/results/` 对应设备文件 |
| 3 | 学习状态词汇：包 IDLE/START/COUNTDOWN/TIMEOUT（含 60 秒 watchdog），Z2M Clear/Learning/Failed（来源相同、词汇不同） | 真机看实际上报走到哪个词 | `docs/handoff/results/` 对应设备文件 |

## 需真机确认的点

- Zone 1 与最近两档耦合的表现（README：Zone 1 couples the two closest bands）。
- 空间学习后静态干扰物（风扇/窗帘）不再触发。
- 60 秒 watchdog：设备学习中失联时状态转 TIMEOUT。
