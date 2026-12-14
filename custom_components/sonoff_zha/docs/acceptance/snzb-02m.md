# SNZB-02M（AirGuard TH Pressure）真机验收对照表

型号 SNZB-02M · quirk `sonoff_snzb02m` · 真机验证状态：**未验证 / not verified**

## 前置条件

- 电池设备会休眠：写配置前先按键唤醒。
- 配对（官方说明）：拔出电池绝缘片上电 → 自动进配对 3 分钟；超时按住 reset 5 秒重进。
- 说明来源：知识库指南仅含安装步骤，使用部分由 quirk 实体推导。

## 配对后设备页应出现的实体

ZHA 标准实体：温度、湿度、气压、电量传感器。

| # | 包新增实体（界面名） | 怎么操作 | 应看到 |
| --- | --- | --- | --- |
| 1 | Temperature compensation（数字） | 写 ±50 内偏移 | 温度读数随之偏移 |
| 2 | Relative humidity compensation（数字） | 同上 | 湿度读数随之偏移 |
| 3 | Pressure compensation（数字） | 写 ±50 hPa 内偏移 | 气压读数随之偏移 |
| 4 | Dew Point（传感器） | 读值 | 露点随上报刷新 |
| 5 | VPD（传感器） | 读值 | VPD（hPa）随上报刷新 |

## 需真机确认的点

- 三个补偿写入后的实际生效与回读。
- 气压补偿的步进/倍率表现（1 步 = 0.01 hPa 倍率写法）。
