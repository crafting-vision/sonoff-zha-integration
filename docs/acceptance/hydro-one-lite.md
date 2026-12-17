# Hydro ONE Lite（无流量计灌溉水阀）真机验收对照表

型号 SWV-ZNU / SWV-ZNE · quirk `sonoff_hydro_one`（duration-only 入口）·
真机验证状态：**未验证 / not verified**

## 前置条件

- **4×AA 电池**（官方配对说明）：装电池 → 自动进配对 3 分钟；超时按住 reset 5 秒重进。
- 接好水源。**本型号无流量计**：没有容量单位选择、没有容量实体、没有水量传感器；
  计划编辑器只有时长模式（选了容积模式会被 quirk 改写回时长）。
- 阀门本体是标准 on/off 开关实体。

## 配对后设备页应出现的实体（按组）

| 组 | 实体 | 操作/应看到 |
| --- | --- | --- |
| 全局 | 1.1 Child lock（开关） | 锁/解锁设备按键 |
| 全局 | 5.1–5.12 每月季节调整（数字×12，1–20=0.1×–2.0×） | 计划浇水量按时长倍率缩放 |
| 手动 | 2.1 Manual irrigation duration（数字，1–719 分钟） | 写入单次浇灌时长 |
| 计划 | 4.1–4.21（索引 0–5、生效日期、开始时分、模式 Duration/Duration_With_Interval、总时长、单次时长 1–60、间隔时长 1–60、重复模式 Odd/Even/Interval/Custom、重复值、星期开关×7、Set/Remove） | 选索引→填参数→**Schedule Set** 应用；**Schedule Remove** 删除 |
| 雨延迟 | 3.1 Rain delay hours 0–168 + 3.2 Rain delay timezone offset + 3.3 Rain delay set / 3.4 Rain delay clear | Set 后计划暂停 N 小时 |
| 状态 | Water leak / Water depletion（二进制传感器×2） | 漏水/缺水时 on |
| 状态 | Water usage duration（传感器，分钟） | 近 1 小时浇灌时长 |

**不应出现**：Capacity Units 选择、任何容量数字、Water usage volume 传感器。

## 与 Z2M 的已知差异（第一版不改）

Owner 2026-12-15 决定：**第一版完全复用知识库原脚本**。以下分歧保持原样，真机试出结论后，结果记到 `docs/handoff/results/` 下对应设备的文件。完整差异清单见仓库里的 `docs/handoff/known-issues.md`。

| # | 差异 | 真机怎么判 | 判了记哪 |
| --- | --- | --- | --- |
| 1 | 手动 0x501D 载荷：包/原件 amount/fail_safe 写 0、字节 3–6 写 0；Z2M（无流量计型号）写 amount=10、fail_safe=10、时长复制+间隔 10（4767-4800） | 设时长浇水一次：按设定时长完成 = 原样可行 | `docs/handoff/results/` 对应设备文件 |
| 2 | 计划载荷不适用字段清零（原件） vs Z2M 写默认值（10/2/3） | 建 Duration_With_Interval 计划到点执行：正常 = 原样可行 | `docs/handoff/results/` 对应设备文件 |
| 3 | 固件门：Z2M 要求 ≥1.1.0 才支持统一单位；包无分支（Lite 无单位 UI，实际只发固定 0x01 升码，影响小） | 抄 **softwareBuildID** 存档即可 | `docs/handoff/results/` 对应设备文件 |

## 需真机确认的点

- 选 Volume 模式时被改写为 Duration 的行为（quirk 保证）。
- 计划 Set/Remove 后的实际排程。
- 设备本体（ONE-Lite 固件）对纯时长配置的实际执行。
