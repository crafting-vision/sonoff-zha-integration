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

## 与 Z2M 的已知差异（第一版不改）

Owner 2026-12-15 决定：**第一版完全复用知识库原脚本**。以下分歧保持原样，真机逐条试出结论后，结果记到 `docs/handoff/results/` 下对应设备的文件。完整差异清单见仓库里的 `docs/handoff/known-issues.md`。

| # | 差异 | 真机怎么判 | 判了记哪 |
| --- | --- | --- | --- |
| 1 | **计划载荷单位字节**（命令 0x06 字节 19）：包/原件把 0x5021 单位码（0=L，1=US gal）原样写入；Z2M 按浇灌映射（0=US gal，1=L）翻译后写（sonoff.ts 305-320、6211-6216） | 选 **Liter** 建 Volume 计划：到点实出 ~设定升数 = 知识库对；实出 ~3.79 倍（美加仑）= Z2M 对 | `docs/handoff/results/` 对应设备文件 |
| 2 | **手动浇水单位字节不跟随选择**（0x501D 字节 7，审计条目"manual-irrigation unit byte not following the unit selection"）：包/原件只写设备上报码或固定 0x01，不随 `2.1 Capacity Units` 变化；Z2M 写翻译后的当前单位（4735-4748、4798） | 选 **US_Gallon** → 按容积手动浇 10：实出按加仑（~37.85 L）= 设备不看此字节（原样无害）或字节另有含义；实出 10 L = 字节确实控制单位、原样有缺陷 | `docs/handoff/results/` 对应设备文件 |
| 3 | 手动 0x501D 字节 3–6 写 0（原件），Z2M 写时长复制+间隔 10；模式清零 vs 恒写默认值 | 同 DUO 表第 2/3 条做法 | `docs/handoff/results/` 对应设备文件 |
| 4 | 固件门：Z2M 要求 ≥1.1.0 才支持统一单位/写 0x5021，包无版本分支 | 先抄 **softwareBuildID**；低于 1.1.0 试 0x5021 写入与英制 | `docs/handoff/results/` 对应设备文件 + 记固件号 |
| 5 | 计划 create_datetime 用 Zigbee 纪元（原件），Z2M 用 Unix 纪元 | Schedule Set 后看设备"创建时间"显示 | `docs/handoff/results/` 对应设备文件 |
| 6 | Z2M 有、包没有的功能：阀门告警设置 0x5020、计划执行状态 0x501F、24h 记录、实时浇灌 0x5006/0x5007 | 不阻塞验收；接手后按需补 | — |

## 需真机确认的点

- 按容积手动浇水（Volume 模式）：达到设定容量即停；保险时长兜底。
- `Water usage volume` 与实际出水量的偏差。
- 计划 Set/Remove 后的实际排程（6 槽）。
- 容量单位切换后的实际浇灌量（上表第 1/2 条的最终判定）。
