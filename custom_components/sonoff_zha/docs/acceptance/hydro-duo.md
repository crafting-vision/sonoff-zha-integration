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

**单位字节偏差**（包内已知、待真机确认）：0x501D 载荷与计划载荷的单位字节按
Z2M 映射翻译（0=US gal，1=L，2=imp gal），与知识库原件不同——详见
`sonoff_hydro_duo` 模块 docstring。真机验收时重点核对：选 Liter 后设备
实际按升浇灌。

## 需真机确认的点

- 手动灌溉写入的启动方式与作用通道（上文加粗处）。
- 计划 Set/Remove 后设备的实际排程行为（6 槽、双通道独立）。
- 容量单位选择与实际浇灌量的一致性（偏差修正的最终验证）。
- 雨延迟时区偏移语义（写入的是 UTC 结束时间戳，偏移参与计算）。
