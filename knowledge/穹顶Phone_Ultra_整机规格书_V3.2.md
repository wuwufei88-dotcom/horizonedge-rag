# 穹顶Phone Ultra 整机规格书

**文档编号**: HE-RD-HW-QD-PHONE-ULTRA-SPEC-V3.2
**产品型号**: HE-QDP-ULTRA-2024 (穹顶Phone Ultra)
**版本**: V3.2
**密级**: 机密 (Confidential)
**发布日期**: 2024-02-28
**编制**: 硬件研发部 / 周明远
**审核**: 硬件研发部总监 / 陈立峰
**批准**: CTO / 张瑞华

---

## 修订记录

| 版本 | 日期 | 变更内容 | 作者 |
|------|------|----------|------|
| V1.0 | 2023-11-15 | 初稿，完成ID锁定 | 周明远 |
| V2.0 | 2024-01-10 | EVT阶段更新，增加完整射频参数 | 周明远 |
| V3.0 | 2024-02-05 | DVT阶段更新，修正摄像头模组规格 | 周明远 |
| V3.1 | 2024-02-20 | 电池方案确定，更新充电参数 | 周明远 |
| V3.2 | 2024-02-28 | 最终确认版，增加可靠性测试结果 | 周明远 |

---

## 1. 产品概述

穹顶Phone Ultra是晖境科技2024年度旗舰智能手机，定位"穹顶"(Flagship)系列，代表公司在移动终端领域的最新技术实力。本产品对标Apple iPhone 16 Pro Max和Samsung Galaxy S24 Ultra，在影像系统、显示技术、充电速度三方面实现差异化竞争优势。

### 1.1 产品定位

- **系列**: 穹顶 (Flagship)
- **目标用户**: 商务精英、摄影爱好者、科技发烧友
- **价格区间**: RMB 6,999 - 8,999
- **生命周期**: 2024年9月 - 2025年9月 (12个月)
- **预计销量**: 120万台 (全球)

### 1.2 核心卖点

1. **影像系统**: 全焦段四摄系统，支持8K@60fps视频录制，AI超级夜景4.0
2. **显示技术**: 6.9英寸三星E7 LTPO AMOLED，峰值亮度4500nit，1-120Hz自适应刷新率
3. **充电体验**: 100W有线超级闪充 (15分钟充至80%) + 50W无线闪充
4. **材质工艺**: 航空级钛合金中框 + 微晶陶瓷玻璃背板
5. **AI能力**: 端侧大模型运行 (Qualcomm AI Engine)，离线实时翻译、AI摄影构图

---

## 2. 整机规格总表

### 2.1 基础参数

| 参数项 | 规格 | 备注 |
|--------|------|------|
| 产品型号 | HE-QDP-ULTRA-2024 | |
| 市场名称 | 穹顶Phone Ultra | HorizonEdge Ultimate |
| 网络制式 | 5G NR (SA+NSA), 4G LTE FDD/TDD, 3G WCDMA, 2G GSM | 全球频段支持 |
| SIM卡 | 双卡双待 (nano-SIM + nano-SIM) | 不支持eSIM (国内版) |
| 操作系统 | HorizonOS 6.0 (基于Android 15) | 自研UI |
| 颜色选项 | 钛空灰 / 星河银 / 曜石黑 / 暮光金 | 共4色 |

### 2.2 处理器与存储

| 参数项 | 规格 | 备注 |
|--------|------|------|
| 平台 | Qualcomm Snapdragon 8 Gen 3 (Custom HE Tuning) | SM8650-AB |
| 制程 | TSMC 4nm (N4P) | |
| CPU | 1x Cortex-X4 @ 3.4GHz + 3x Cortex-A720 @ 3.2GHz + 2x Cortex-A720 @ 3.0GHz + 2x Cortex-A520 @ 2.3GHz | 定制频率 |
| GPU | Adreno 750 @ 1.0GHz | 定制频率 |
| NPU | Qualcomm Hexagon NPU | 支持端侧70亿参数模型 |
| RAM | 12GB / 16GB / 24GB LPDDR5X | Samsung K3LK4K40BM-BGCN |
| ROM | 256GB / 512GB / 1TB UFS 4.0 | Samsung KLUEG8UHDB-C2E1 / Micron |
| 存储组合 | 12+256, 16+512, 16+1TB, 24+1TB (限量版) | |
| 扩展存储 | 不支持 microSD | |

### 2.3 显示屏

| 参数项 | 规格 | 备注 |
|--------|------|------|
| 屏幕尺寸 | 6.9英寸 (对角) | |
| 面板类型 | Samsung E7 AMOLED LTPO | Dynamic AMOLED 3X |
| 分辨率 | 3200 x 1440 (QHD+) | 516 PPI |
| 刷新率 | 1-120Hz LTPO自适应 | 7档自动调节: 1/10/24/30/60/90/120 |
| 触控采样率 | 240Hz (游戏模式 480Hz) | |
| 峰值亮度 (HBM) | 1800 nit (高亮模式) | |
| 峰值亮度 (局部) | 4500 nit (HDR局部峰值) | |
| HDR支持 | HDR10+, Dolby Vision, HLG | |
| 色域 | DCI-P3 100%, sRGB 100% | |
| 色深 | 10-bit (10.7亿色) | |
| 色准 | Delta E < 0.5 (出厂校准) | JNCD < 0.3 |
| 对比度 | 5,000,000:1 (静态) | |
| 玻璃 | 穹顶盾甲玻璃 (HorizonEdge Shield Glass 2.0) | 自研微晶玻璃 |
| 表面处理 | 抗眩光 + 抗指纹涂层 | AF 2.0 |

### 2.4 影像系统

| 参数项 | 规格 | 备注 |
|--------|------|------|
| **后置主摄** | Sony LYT-900, 50MP, 1"型传感器, 1.6μm单像素, f/1.6 | OIS, 7P镜片, 双核对焦 |
| **后置超广角** | Sony IMX890, 50MP, 1/1.56"传感器, f/2.2, 112度FOV | 支持微距 (最近2.5cm) |
| **后置3x长焦** | Sony IMX858, 50MP, 1/2.51"传感器, f/2.0, 等效75mm | OIS, 6P镜片, 最近对焦25cm |
| **后置5x潜望长焦** | Sony IMX890(定制), 50MP, 1/1.56"传感器, f/2.6, 等效125mm | OIS, 潜望式棱镜, 最近对焦40cm |
| **激光对焦** | ST VL53L8CX dToF传感器 | 8x8区域对焦 |
| **色温传感器** | AMS TCS3430 | 多光谱色温检测 |
| **后置闪光灯** | 双色温LED闪光灯 | 暖色+冷色 |
| **后置视频录制** | 8K@60fps, 4K@120fps, 1080P@480fps | HDR10+, Dolby Vision |
| **前置主摄** | Sony IMX816, 32MP, 1/2.8"传感器, f/2.0 | 支持AF, 4K@60fps |
| **前置3D深度** | 结构光3D人脸识别模组 | 支付级安全 |
| **影像芯片** | HE ImageCore V3 (自研ISP) | 14-bit RAW处理 |

### 2.5 电池与充电

| 参数项 | 规格 | 备注 |
|--------|------|------|
| 电池容量 (典型值) | 5500 mAh (双电芯, 2750mAh x 2) | 等效21.3Whr |
| 电池容量 (额定值) | 5350 mAh | |
| 电池类型 | 硅碳负极锂离子电池 | 能量密度 780Wh/L |
| 有线充电 | 100W HE SuperVOOC 4.0 | USB-C to USB-C |
| 无线充电 | 50W HE AirCharge 2.0 | Qi 2.0 兼容 |
| 反向无线充电 | 10W | 支持耳机/手表充电 |
| 充电协议 | USB PD 3.1 (PPS), QC 5.0 | |
| 充电速度 (有线) | 0-50%: 8min / 0-80%: 15min / 0-100%: 25min | 25度环境温度 |
| 充电速度 (无线) | 0-50%: 18min / 0-100%: 42min | HE 50W无线充电座 |

### 2.6 物理规格

| 参数项 | 规格 |
|--------|------|
| 高度 | 163.2 mm |
| 宽度 | 76.8 mm |
| 厚度 | 8.4 mm (不含摄像头凸起) |
| 摄像头凸起厚度 | 11.2 mm |
| 重量 | 225g (玻璃版) / 218g (素皮版) |
| 中框材质 | 航空级TC4钛合金 (Ti-6Al-4V) |
| 背板材质 | 微晶陶瓷玻璃 / 可选素皮 (暮光金) |
| 正面玻璃 | 穹顶盾甲玻璃 2.0 |
| 按键 | 钛合金音量键 + 电源键 + 静音拨片 |
| 接口 | USB Type-C 3.2 Gen 2 (10Gbps) |
| SIM卡槽 | 双nano-SIM, 钛合金托盘 |

### 2.7 防护与认证

| 参数项 | 规格 |
|--------|------|
| 防水防尘 | IP68 (IEC 60529), 1.5m水深30分钟 |
| 跌落测试 | MIL-STD-810H (1.5m, 26面) |
| 指纹识别 | 超声波屏下指纹 (Qualcomm 3D Sonic Max Gen 3) |
| 面部识别 | 3D结构光 (支付级安全) |
| 音频 | 立体声双扬声器 (Dolby Atmos), 三麦克风降噪 |
| 振动马达 | X轴线性马达 (横向, 大尺寸) |
| SAR值 (头部) | ≤ 1.0 W/kg (10g) |
| SAR值 (身体) | ≤ 2.0 W/kg (10g) |

---

## 3. 射频与连接

| 参数项 | 规格 | 备注 |
|--------|------|------|
| Wi-Fi | Wi-Fi 7 (802.11be), 2.4/5/6GHz | 理论峰值 5.8Gbps |
| 蓝牙 | Bluetooth 5.4 | LE Audio, Auracast |
| NFC | 支持 (读取/卡模拟/P2P) | NXP SN220 |
| UWB | 支持 (精准空间感知) | NXP SR200 |
| 卫星定位 | GPS (L1+L5), GLONASS, Galileo (E1+E5a), BeiDou (B1I+B1C+B2a), QZSS, NavIC | 双频定位 |
| 蜂窝基带 | Qualcomm X75 5G Modem-RF | |
| 5G频段 | n1/n2/n3/n5/n7/n8/n12/n14/n20/n25/n26/n28/n29/n30/n38/n40/n41/n48/n66/n70/n71/n75/n76/n77/n78/n79 | 全球版 |
| MIMO | 4x4 MIMO (Sub-6GHz) | |
| eSIM | 国际版支持 | |

---

## 4. 传感器

| 传感器 | 型号 | 用途 |
|--------|------|------|
| 加速度计+陀螺仪 | Bosch BMI270 | 姿态检测, 游戏, 防抖 |
| 磁力计 | AKM AK09970D | 电子罗盘 |
| 气压计 | Bosch BMP581 | 海拔检测, 辅助定位 |
| 环境光传感器 | AMS TCS3720 | 自动亮度 + 色温调节 |
| 接近传感器 | ST VL53L8CX (复用dToF) | 通话息屏 |
| 超声波指纹 | Qualcomm 3D Sonic Max Gen 3 | 屏下指纹识别 |
| 霍尔传感器 | Diodes AH1902 | 翻盖皮套检测 |
| 红外遥控 | 红外发射管 | 家电遥控 |

---

## 5. 包装清单

| 项目 | 数量 | 规格说明 |
|------|------|----------|
| 手机主机 | 1 | 穹顶Phone Ultra |
| 充电器 | 1 | HE 100W GaN充电器 (USB-C) |
| 数据线 | 1 | USB-C to USB-C, 1.5m, 6A, 编织线 |
| SIM卡针 | 1 | 钛合金卡针 |
| 保护壳 | 1 | 透明TPU定制壳 (环保材质) |
| 快速指南 | 1 | 多语言 |
| 保修卡 | 1 | |
| 品牌贴纸 | 1套 | |

---

## 6. 环境与可靠性

| 测试项 | 标准 | 结果 |
|--------|------|------|
| 高温运行 | 55度, 96小时 | 通过 |
| 低温运行 | -20度, 96小时 | 通过 |
| 高温高湿 | 55度/93%RH, 168小时 | 通过 |
| 温度循环 | -40度~85度, 100循环 | 通过 |
| 盐雾测试 | 5% NaCl, 35度, 48小时 | 通过 |
| UV老化 | ASTM G154, 500小时 | 通过 |
| 按键寿命 | 100万次按压 | 通过 |
| USB插拔 | 15,000次 | 通过 |
| 软压测试 | 25kgf, 1000次 | 通过 |
| 滚筒跌落 | 0.5m, 200次 | 通过 |

---

## 7. 附录

### 7.1 术语表

| 缩写 | 全称 | 说明 |
|------|------|------|
| EVT | Engineering Verification Test | 工程验证测试 |
| DVT | Design Verification Test | 设计验证测试 |
| PVT | Production Verification Test | 生产验证测试 |
| MP | Mass Production | 量产 |
| HBM | High Brightness Mode | 高亮度模式 |
| LTPO | Low-Temperature Polycrystalline Oxide | 低温多晶氧化物 |
| HDR | High Dynamic Range | 高动态范围 |
| OIS | Optical Image Stabilization | 光学图像防抖 |
| dToF | Direct Time of Flight | 直接飞行时间 |
| HBM | High Brightness Mode | 高亮度模式 |

### 7.2 参考文档

- HE-RD-PLATFORM-S8G3-REF-2023: 骁龙8 Gen 3平台参考设计
- HE-RD-DISPLAY-E7-AMSG-V1.0: 三星E7 AMOLED模组规格书
- HE-RD-CAM-LYT900-IMPL-V2.1: Sony LYT-900摄像头模组实现指南
- HE-RD-BATT-SIC-5500-V1.0: 5500mAh硅碳负极电池规格书
- HE-RD-CHG-100W-SVOOC-V2.0: 100W SuperVOOC充电方案设计指南

---

*本文档为晖境科技股份有限公司机密文件，未经授权不得复制、分发或泄露。*
*HorizonEdge Technology Co., Ltd. - Confidential & Proprietary*
