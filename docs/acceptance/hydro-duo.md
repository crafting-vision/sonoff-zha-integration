# Hydro DUO（双通道灌溉水阀）真机验收对照表

型号 SWV-ZF2E / SWV-ZF2U / SWV-ZF2 / SWV-ZN2E / SWV-ZN2U · quirk `sonoff_hydro_duo` ·
真机验证状态：**未验证 / not verified**

## 前置条件

- **4×AA 电池**（官方配对说明）：装电池 → 自动进配对 3 分钟；超时按住 reset 5 秒重进。
- 接好水源。容量单位先在 `2.1 Capacity Units` 选定，所有容量数值按它解释。
- 阀门通道本体是标准 on/off 开关实体（CH1/CH2 各一）。

## 配对后设备页应出现的实体（按组）

| 组 | 实体 | 操作/应看到 |
| --- | --- | --- |
| 全局 | 1.1 Child lock（开关） | 锁/解锁设备按键 |
| 全局 | 2.1 Capacity Units（选择 L/US gal/imp gal） | 换单位后容量实体的解释随之变化 |
| 全局 | 7.1–7.12 每月季节调整（数字×12，1–20=0.1×–2.0×） | 写入后计划浇水量按倍率缩放 |
| 手动 | 3.1 Manual irrigation mode（选择 Duration/Volume）+ 3.2 时长 + 3.3 容量 + 3.4 容量保险时长 | 写入单次灌溉配置；**由写入直接启动还是设备按键启动、走哪个通道——待真机确认** |
| CH1 计划 | 5.1–5.23（索引 0–5、生效时间、模式 Duration/Volume/Duration_With_Interval、总时长、单次时长、间隔时长、容量、保险时长、重复模式 Odd/Even/Interval/Custom、重复值、星期一~日开关×7、Set/Remove 按钮） | 选索引→填参数→**Schedule Set** 应用；**Schedule Remove** 删除该槽 |
| CH2 计划 | 6.1–6.23（同 CH1，独立一套） | 同上 |
| 雨延迟 | 4.1 小时 0–168 + 4.2 时区偏移 −12–14 + 4.3 Rain delay set / 4.4 Rain delay clear 按钮 | Set 后计划暂停 N 小时；Clear 提前解除 |
| 状态 | Water leak / Water shortage（二进制传感器×2） | 漏水/缺水时 on |
| 状态 | CH1/CH2 Hour irrigation duration（传感器×2，分钟）+ Hour irrigation volume（传感器） | 近 1 小时浇灌时长/水量 |

## 与 Z2M 的已知差异（第一版不改）

Owner 2026-12-15 决定：**第一版对 SONOFF 已做好的 ZHA 脚本完全复用，不做额外修改**。以下与 Z2M（zigbee-herdsman-converters release 26.89.0，`src/devices/sonoff.ts`）的分歧**全部保持知识库原样**，真机验收时逐条试出"哪边是对的"，结论记到 `docs/handoff/results/` 下对应设备的文件（作为接手后迭代的依据）。完整差异清单见仓库里的 `docs/handoff/known-issues.md`。

| # | 差异 | 真机怎么判 | 判了记哪 |
| --- | --- | --- | --- |
| 1 | **单位字节**：包/知识库原件把 0x5021 单位码（0=L，1=US gal，2=imp gal）原样写进 0x501D 字节 7 与计划载荷字节 19；Z2M 按浇灌映射（0=US gal，1=L，2=imp gal）写（sonoff.ts 305-320、4745-4786、6211-6216） | 选 **Liter** → 按容积浇 10：实出 ~10 L = 知识库对；实出 ~37.85 L（10 美加仑）= Z2M 对 | `docs/handoff/results/` 对应设备文件 |
| 2 | 手动 0x501D 载荷字节 3–6：包/原件写 0，Z2M 写时长复制[3..4]+间隔 10（4786-4800；其解码把 [3..4] 当时长，6030-6033） | 设时长 25 分钟浇一次：按 25 分钟停 = 设备不看 [3..4]；立即停/0 分钟 = Z2M 对 | `docs/handoff/results/` 对应设备文件 |
| 3 | 模式清零：包按模式把不适用字段清 0，Z2M 恒写有效值（Volume 模式 amount=30、fail_safe=10 等默认） | Duration 模式浇水正常完成 = 原样可行；设备报错/异常中断 = Z2M 对 | `docs/handoff/results/` 对应设备文件 |
| 4 | **固件门**：Z2M 规定 SWV-ZF2 ≥1.0.9（其余单通道 ≥1.1.0）才支持统一单位（英制码 2、写 0x5021），旧固件不写并告警（290-337、5290-5300）；包无版本分支，无条件写 | 先抄设备 **softwareBuildID**；低于阈值时试英制 + 0x5021 写入：设备接受 = 无门也可；被拒/行为怪 = 缺门 | `docs/handoff/results/` 对应设备文件 + 记固件号 |
| 5 | 计划载荷 create_datetime（[24..27]）：包/原件用 Zigbee 纪元，Z2M 用 Unix 纪元（差 946684800 秒，6270-6287） | Schedule Set 后设备屏上/回读的"创建时间"正确 = 包对；错 30 年 = Z2M 对 | `docs/handoff/results/` 对应设备文件 |
| 6 | 0x501D 解码：包只取 [1..2] 当时长，Z2M 取 [3..4]‖[1..2]（6027-6033） | 设备上报后包内时长实体与设备屏显一致即可 | `docs/handoff/results/` 对应设备文件 |
| 7 | 0x500C 状态位图：包解 bit1=漏水、bit0/bit4=缺水、bit2=防冻（Z2M 无此位）；Z2M 另有 bit3/bit5=fail_safe（4596-4620），包不解 | 制造缺水/漏水：实体名称与实际状态对上；看设备是否有"保险触发"类状态漏报 | `docs/handoff/results/` 对应设备文件 |
| 8 | 小时浇水量传感器（0x501B）：Z2M 标单位 L 按原始值发布（10380-10395），包无单位 | 与实际量杯对比一次，确认设备上报的原始值单位 | `docs/handoff/results/` 对应设备文件 |
| 9 | Z2M 有、包没有的功能：阀门告警设置 0x5020、计划执行状态 0x501F、24h 记录命令 0x00、实时浇灌 0x5006/0x5007 | 不阻塞验收；接手后按需求补 | — |

## 需真机确认的点

- 手动灌溉写入的启动方式与作用通道（上文加粗处）。
- 计划 Set/Remove 后设备的实际排程行为（6 槽、双通道独立）。
- 容量单位选择与实际浇灌量的一致性（上表第 1 条的最终判定）。
- 雨延迟时区偏移语义（写入的是 UTC 结束时间戳，偏移参与计算）。
