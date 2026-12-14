# Hydro ONE（带流量计灌溉水阀）真机验收对照表

型号 SWV-ZFU / SWV-ZFE · quirk `sonoff_hydro_one`（完整版入口）·
真机验证状态：**未验证 / not verified**

## 前置条件

- **4×AA 电池**（官方配对说明）：装电池 → 自动进配对 3 分钟；超时按住 reset 5 秒重进。
- 接好水源；按容积浇水与 `Water usage volume` 依赖内置流量计（ONE 型号才有——Lite 型号是另一个 duration-only 入口）。
- 容量单位先在 `2.1 Capacity Units` 选定。
- 阀门本体是标准 on/off 开关实体。

## 配对后设备页应出现的实体（按组）

| 组 | 实体 | 操作/应看到 |
| --- | --- | --- |
| 全局 | 1.1 Child lock（开关） | 锁/解锁设备按键 |
| 全局 | 2.1 Capacity Units（选择 L/US gal/imp gal） | 容量解释随之变化 |
| 全局 | 6.1–6.12 每月季节调整（数字×12，1–20=0.1×–2.0×） | 计划浇水量按倍率缩放 |
| 手动 | 3.1 Manual Irrigation Mode（Duration/Volume）+ 3.2 时长 + 3.3 容量 + 3.4 容量保险时长 | 写入单次灌溉配置 |
| 计划 | 5.1–5.23（索引 0–5、生效时间、模式 Duration/Volume/Duration_With_Interval、总时长、单次时长 1–60、间隔时长 1–60、容量、保险时长、重复模式 Odd/Even/Interval/Custom、重复值、星期开关×7、Set/Remove） | 选索引→填参数→**Schedule Set** 应用；**Schedule Remove** 删除 |
| 雨延迟 | 4.1 小时 0–168 + 4.2 时区偏移 + 4.3 Rain delay set / 4.4 Rain delay clear | Set 后计划暂停 N 小时 |
| 状态 | Water leak / Water depletion（二进制传感器×2） | 漏水/缺水时 on |
| 状态 | Water usage duration（传感器，分钟） | 近 1 小时浇灌时长 |
| 状态 | Water usage volume（传感器） | 近 1 小时浇灌水量（流量计） |

## 需真机确认的点

- 按容积手动浇水（Volume 模式）：达到设定容量即停；保险时长兜底。
- `Water usage volume` 与实际出水量的偏差。
- 计划 Set/Remove 后的实际排程（6 槽）。
- 容量单位切换后的实际浇灌量。
