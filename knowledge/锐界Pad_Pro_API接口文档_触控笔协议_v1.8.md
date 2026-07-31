# 锐界Pad Pro 触控笔协议接口文档

**文档编号**: HE-RD-SW-RJ-PAD-PRO-STYLUS-API-V1.8
**产品型号**: HE-RJP-PRO-2024 (锐界Pad Pro)
**适用配件**: HE Stylus Pen 2nd Gen (型号: HE-PEN-G2)
**API版本**: v1.8
**密级**: 内部 (Internal)
**发布日期**: 2024-03-10
**编制**: 嵌入式软件研发部 / 触控与外设协议组
**主要作者**: 郑宇航 (高级嵌入式工程师)
**审核**: 软件研发部总监 / 林晓东

---

## 修订记录

| 版本 | 日期 | 变更内容 | 作者 |
|------|------|----------|------|
| v1.0 | 2023-08-15 | 初稿, 基础触控协议 | 郑宇航 |
| v1.1 | 2023-09-20 | 新增倾斜检测协议 | 郑宇航 |
| v1.2 | 2023-10-10 | 新增压力等级扩展(2048→4096) | 郑宇航 |
| v1.3 | 2023-11-05 | 新增悬浮光标(Hover)支持 | 郑宇航 |
| v1.4 | 2023-12-10 | 新增双击切换工具快捷手势 | 郑宇航 |
| v1.5 | 2024-01-15 | 功耗优化: 新增休眠/唤醒协议 | 郑宇航 |
| v1.6 | 2024-02-01 | 新增磁吸充电状态上报 | 郑宇航 + 陈浩然 |
| v1.7 | 2024-02-20 | 固件OTA协议定义 | 郑宇航 |
| v1.8 | 2024-03-10 | 新增Find My Pen定位功能协议 | 郑宇航 |

---

## 1. 概述 (Overview)

### 1.1 文档目的

本文档定义锐界Pad Pro与HE Stylus Pen 2nd Gen之间的通信协议接口。此文档面向:
- **嵌入式驱动开发工程师**: 实现触控笔驱动层
- **Framework开发工程师**: 实现Android Input系统适配层
- **应用开发工程师**: 利用触控笔高级特性 (压力、倾斜等)
- **测试工程师**: 验证触控笔功能符合性

### 1.2 系统架构

```
┌──────────────────────────────────────────────────────┐
│                    Android Application                 │
│  (绘图App / 笔记App / UI系统)                          │
├──────────────────────────────────────────────────────┤
│            Android Input Framework (InputReader)       │
│  MotionEvent: pressure, tilt, orientation, distance    │
├──────────────────────────────────────────────────────┤
│         HE Stylus HAL (Hardware Abstraction Layer)    │
│  HE_StylusService: 协议解析 / 坐标转换 / 笔迹预测      │
├──────────────────────────────────────────────────────┤
│       Kernel Driver (he_stylus.ko)                    │
│  I2C/SPI通信 / 中断处理 / 电源管理                     │
├──────────────────────────────────────────────────────┤
│          Touch Panel Controller (ILI7807S)            │
│  触控面板 + 触控笔专用感应层 (Active ES)               │
├──────────────────────────────────────────────────────┤
│       HE Stylus Pen 2nd Gen (BLE + Active ES)        │
│  MCU: Nordic nRF52840 / 压力传感器 / 陀螺仪 / 磁力计   │
└──────────────────────────────────────────────────────┘
```

### 1.3 关键性能指标

| 指标 | 规格 | 备注 |
|------|------|------|
| 压力等级 | 4096 levels (12-bit) | v1.2起升级, 原2048 |
| 笔尖精度 | ±0.3mm (中心区域) | 13.2英寸面板 |
| 倾斜检测范围 | 0° - 60° (俯仰角) | ±1° 精度 |
| 采样率 | 240Hz (标准) / 360Hz (游戏模式) | |
| 报点率 | 240pps (标准) / 360pps (游戏模式) | |
| 悬浮高度 | 最大10mm (Hover检测) | |
| 初始响应延迟 | <12ms (从笔尖触碰到首帧渲染) | 硬件+软件管线 |
| 待机时间 | 30天 (满电) | 每天2小时使用 |
| 充电时间 | 30分钟充至100% | 磁吸充电, 5V/200mA |
| 连接方式 | BLE 5.2 + Active Electrostatic (ES) | 双通道 |
| 防手掌误触 | 支持 (Palm Rejection) | 算法级 |

---

## 2. 连接与配对流程 (Connection Flow)

### 2.1 首次配对

```
Pad                           Stylus Pen
 |                                  |
 |  (1) 磁吸充电器吸附           |
 |      → 激活配对模式              |
 |                                  |
 |  (2) BLE广播 (Pen MAC + 电量) |
 |<---------------------------------|
 |                                  |
 |  (3) BLE连接请求                 |
 |--------------------------------->|
 |                                  |
 |  (4) 安全配对 (OOB via NFC触碰) |
 |<===============================>|
 |                                  |
 |  (5) 交换能力参数                |
 |<===============================>|
 |  (Capability Exchange)           |
 |  - 压力等级                      |
 |  - 倾斜支持                      |
 |  - 固件版本                      |
 |  - 笔尖类型 (标准/软笔尖)        |
 |                                  |
 |  (6) Active ES通道注册           |
 |--------------------------------->|
 |  (触控面板激活笔感应层)          |
 |                                  |
 |  (7) 配对完成, 进入正常使用      |
```

### 2.2 快速重连 (Reconnection)

- 笔从磁吸充电器取下 → 加速度计检测运动 → 自动BLE广播 → Pad识别MAC → 100ms内恢复连接
- 笔在悬浮范围内(≤10mm) → Active ES通道自动激活 → 无需BLE重连即可使用基本触控

### 2.3 多笔支持

- 单个Pad最多同时连接2支触控笔
- 每支笔有唯一8字节UID (Unique ID)
- 支持笔ID区分实现双人同时书写/绘画

---

## 3. 数据包格式 (Data Packet Format)

### 3.1 Active ES通道数据包 (主数据通道)

Active ES通道用于实时笔迹传输, 高带宽低延迟。

```
Byte Offset | 0        | 1        | 2-3      | 4-5      | 6-7    | 8       | 9       | 10-11
------------|----------|----------|----------|----------|--------|---------|---------|----------
Field       | Sync(0xAA)| PacketID | X Coord  | Y Coord  | Pressure| Tilt X | Tilt Y  | CRC-16
Bits        | 8        | 8        | 13       | 13       | 12     | 7       | 7       | 16
------------|----------|----------|----------|----------|--------|---------|---------|----------

Total: 12 bytes per packet @ 240Hz = 2.88 KB/s (raw data rate)
```

**字段说明**:

| 字段 | 位宽 | 范围 | 说明 |
|------|------|------|------|
| Sync | 8 bits | 0xAA | 同步字, 标识数据包开始 |
| PacketID | 8 bits | 0-255 | 递增序列号, 用于丢包检测 |
| X Coord | 13 bits | 0-8191 | X轴坐标 (13.2"面板下0.025mm/unit → 0-204.8mm) |
| Y Coord | 13 bits | 0-8191 | Y轴坐标 |
| Pressure | 12 bits | 0-4095 | 压力值 (0=悬空/未接触, 1-4095=接触压力) |
| Tilt X | 7 bits | -64 to +63 | X轴倾斜角 (signed), 每单位约1° |
| Tilt Y | 7 bits | -64 to +63 | Y轴倾斜角 (signed) |
| CRC-16 | 16 bits | — | CCITT CRC-16校验 (poly: 0x1021) |

### 3.2 BLE命令通道数据包 (控制通道)

BLE通道用于命令交互和状态同步, 较低带宽。

```
Byte Offset | 0        | 1        | 2         | 3-N       | N+1-N+2
------------|----------|----------|-----------|-----------|----------
Field       | Sync(0xBB)| Command  | Data Len  | Data      | CRC-16
Bits        | 8        | 8        | 8         | variable  | 16
------------|----------|----------|-----------|-----------|----------
```

### 3.3 BLE通知包 (笔→Pad)

```
Byte Offset | 0        | 1        | 2         | 3-N
------------|----------|----------|-----------|-----------
Field       | Sync(0xCC)| EventID  | Data Len  | Data
Bits        | 8        | 8        | 8         | variable
```

---

## 4. 压力等级 (Pressure Levels)

### 4.1 压力曲线

压力传感器输出4096级 (12-bit ADC采样, 经16点校准曲线线性化)。

```
Pressure (4096 Levels)
    ^
4095|                                    ●●●●●
    |                               ●●●●
    |                          ●●●●
3000|                     ●●●●         ← 正常书写区间
    |                ●●●●
    |           ●●●●
2000|      ●●●●
    |  ●●●●
1000|●●
    |●
   0+──────────────────────────────────────> Force (gf)
    0     5    10   20   30   50   100  300
         ↑                  ↑            ↑
      最小触发力        签字笔压力     最大检测力
     (1.5gf)           (50gf)        (300gf)
```

### 4.2 压力映射 (Android MotionEvent)

```c
// HE Stylus HAL: 压力值到Android MotionEvent映射
#define HE_STYLUS_PRESSURE_MIN      0     // 悬空
#define HE_STYLUS_PRESSURE_TOUCH    80    // 轻触阈值 (1.5gf)
#define HE_STYLUS_PRESSURE_NORMAL   500   // 正常书写
#define HE_STYLUS_PRESSURE_FIRM     2000  // 重压
#define HE_STYLUS_PRESSURE_MAX      4095  // 极限

// 映射到 Android [0.0, 1.0] 范围
float android_pressure = (float)(raw_pressure) / 4095.0f;
```

---

## 5. 倾斜检测 (Tilt Detection)

### 5.1 坐标系统

```
          Z (垂直于屏幕)
          ↑
          │  笔身
          │ /
          │/   θ (俯仰角Tilt, 0°=垂直于屏幕)
          ●────────→ X (屏幕水平方向)
         /|
        / |
       /  |
      Y   φ (方位角Azimuth, 0°=屏幕上方)
  (屏幕垂直方向)
```

### 5.2 倾斜角计算

```c
// 从7-bit signed raw values转换为角度
// raw_tilt_x, raw_tilt_y range: [-64, +63]

float tilt_degrees = sqrtf(
    (raw_tilt_x / 64.0f) * (raw_tilt_x / 64.0f) +
    (raw_tilt_y / 64.0f) * (raw_tilt_y / 64.0f)
) * 90.0f;  // 0° to 90°

float azimuth_degrees = atan2f(raw_tilt_y, raw_tilt_x) * 180.0f / M_PI;
// azimuth: 0° to 360°, where 0° = top of screen
```

### 5.3 倾斜笔触效果 (应用层参考)

| 倾斜角 | 效果建议 |
|--------|----------|
| 0°-15° | 标准笔触, 细线 |
| 15°-30° | 笔触开始变宽 (铅笔效果) |
| 30°-45° | 明显宽笔触 (阴影/涂色) |
| 45°-60° | 最大宽笔触 (大面积涂抹) |
| >60° | 触发笔侧功能 (橡皮擦模式) |

---

## 6. 防手掌误触 (Palm Rejection)

### 6.1 工作原理

触控面板(ILI7807S)使用Active ES技术区分:
- **触控笔信号**: 通过专用感应层 (Active ES) 检测笔尖的主动信号
- **手掌信号**: 通过电容触控层检测, 但被固件标记为"手掌"并过滤

### 6.2 Palm Rejection判定逻辑

```
1. 触控笔在悬浮范围内 (≤10mm) → 启用Palm Rejection模式
2. 触控面板检测到大面积接触 (触控面积>200mm²) → 标记为手掌
3. 手掌接触区域内的触控事件 → 上报为 TOOL_TYPE_PALM → 应用忽略
4. 笔尖接触事件 → 正常上报为 TOOL_TYPE_STYLUS
5. 笔离开悬浮范围3秒后 → 退出Palm Rejection模式
```

### 6.3 配置参数

```c
// he_stylus_palm_config_t
typedef struct {
    uint16_t palm_area_threshold_mm2;    // 200 mm² (默认)
    uint8_t  hover_range_mm;             // 10 mm (笔悬浮检测范围)
    uint16_t palm_exit_timeout_ms;       // 3000 ms (笔离开后退出PR等待)
    uint8_t  palm_zones;                 // 手掌区域分级: 0=手腕以下, 1=前臂, 2=全掌
    bool     enable_edge_rejection;      // 屏幕边缘额外过滤
} he_stylus_palm_config_t;
```

---

## 7. 命令集 (Command Set)

### 7.1 命令列表

| 命令码 | 方向 | 命令名称 | 说明 |
|--------|------|----------|------|
| 0x01 | P→S | CMD_GET_INFO | 查询笔的硬件/固件信息 |
| 0x02 | S→P | RSP_INFO | 返回笔的信息 |
| 0x03 | P→S | CMD_GET_STATUS | 查询笔的当前状态 |
| 0x04 | S→P | RSP_STATUS | 返回笔的状态 (电量/温度/连接状态) |
| 0x05 | P→S | CMD_SET_MODE | 设置笔的工作模式 |
| 0x06 | P→S | CMD_SET_PRESSURE_CURVE | 设置压力曲线 |
| 0x07 | P→S | CMD_START_FW_UPDATE | 启动固件更新流程 |
| 0x08 | S→P | EVT_BUTTON_PRESS | 笔身按键事件(上按键) |
| 0x09 | S→P | EVT_BUTTON_RELEASE | 笔身按键释放事件 |
| 0x0A | S→P | EVT_DOUBLE_TAP | 双击笔身快捷手势 |
| 0x0B | S→P | EVT_LOW_BATTERY | 低电量告警 (<15%) |
| 0x0C | P→S | CMD_SLEEP | 强制笔进入休眠模式 |
| 0x0D | S→P | EVT_WAKE_UP | 笔从休眠中唤醒 |
| 0x0E | P→S | CMD_FIND_MY_PEN | 触发"查找笔"功能 (蜂鸣+LED闪烁) |
| 0x0F | P→S | CMD_FACTORY_RESET | 恢复出厂设置 |

### 7.2 详细命令说明

#### 0x01 CMD_GET_INFO — 查询笔信息

```
Request (Pad→Stylus):
  [0xBB] [0x01] [0x00] [CRC16]

Response (Stylus→Pad):
  [0xBB] [0x02] [0x20] [
    UID[8],              // 唯一标识符
    FW_Version[4],       // 固件版本 (e.g. 0x01 0x08 0x00 0x00 = v1.8.0)
    HW_Revision[2],      // 硬件版本
    Max_Pressure[2],     // 最大压力等级 (4096)
    Capability_Flags[2], // 能力标志位
    Color[3],            // 笔身颜色 RGB
    Tip_Type[1],         // 笔尖类型 (0x00=标准, 0x01=软笔尖)
    Battery_Design_mAh[2], // 电池设计容量
    Manufacturer[8]      // 制造商字符串
  ] [CRC16]
```

**Capability Flags**:

| Bit | 能力 | 说明 |
|-----|------|------|
| 0 | TILT_SUPPORT | 支持倾斜检测 |
| 1 | PRESSURE_4096 | 支持4096级压力 |
| 2 | HOVER_SUPPORT | 支持悬浮检测 |
| 3 | DOUBLE_TAP | 支持双击手势 |
| 4 | BLE_AUDIO | 支持Find My Pen蜂鸣 |
| 5 | WIRELESS_CHARGE | 支持无线充电 |
| 6-15 | Reserved | |

#### 0x05 CMD_SET_MODE — 设置笔工作模式

```
Request (Pad→Stylus):
  [0xBB] [0x05] [0x02] [
    Mode[1],     // 0x00=Normal, 0x01=LowPower, 0x02=Gaming(360Hz)
    Options[1]   // Bit 0: 启用倾斜, Bit 1: 启用悬浮, ...
  ] [CRC16]
```

**模式说明**:

| 模式 | 采样率 | 功耗 | 延迟 | 适用场景 |
|------|--------|------|------|----------|
| Normal (0x00) | 240Hz | ~2.5mA | 12ms | 日常笔记、绘图 |
| LowPower (0x01) | 120Hz | ~1.2mA | 18ms | 长时间会议记录 |
| Gaming (0x02) | 360Hz | ~4.5mA | 8ms | 游戏、快速草图 |

#### 0x0A EVT_DOUBLE_TAP — 双击手势

```
Notification (Stylus→Pad):
  [0xCC] [0x0A] [0x01] [
    Action_Registered[1]  // 0x00=Pending(等待应用确认), 0x01=Accepted, 0x02=Rejected
  ] (no CRC for notifications < 8 bytes)
```

双击手势支持的动作 (由应用层配置):
- 切换工具 (画笔 ↔ 橡皮擦)
- 撤销 (Undo)
- 截屏
- 返回主屏幕

#### 0x0E CMD_FIND_MY_PEN — 查找笔

```
Request (Pad→Stylus):
  [0xBB] [0x0E] [0x01] [
    Volume[1]  // 蜂鸣器音量: 0x00=Off, 0x01=Low, 0x02=Medium, 0x03=High
  ] [CRC16]
```

笔收到此命令后:
1. 蜂鸣器发出"嘀嘀"声 (持续30秒或直到用户拿起笔)
2. LED指示灯闪烁 (白色, 2Hz)
3. 蓝牙RSSI上报给Pad用于近场定位 (信号强度指示)

---

## 8. 固件更新协议 (Firmware Update)

### 8.1 固件包格式

```
Offset  | Size     | Field
--------|----------|-------------------------
0x00    | 4 bytes  | Magic Number (0x48455046 = "HEPF")
0x04    | 2 bytes  | FW Version (major.minor)
0x06    | 2 bytes  | FW Build Number
0x08    | 2 bytes  | Target HW Revision
0x0A    | 4 bytes  | Image Size (bytes)
0x0E    | 4 bytes  | Image CRC-32
0x12    | 32 bytes | SHA-256 Hash
0x32    | N bytes  | Firmware Binary
```

### 8.2 更新流程

```
1. Pad发送 CMD_START_FW_UPDATE (0x07) with Total_Size
2. Stylus回复 ACK (0x00) + 等待接收
3. Pad分段发送固件数据 (每包512 bytes)
4. 每包Sticky回复ACK/NACK
5. 全部发送完后, Pad发送 CMD_FW_VERIFY
6. Stylus校验SHA-256 → 回复OK/FAIL
7. 校验成功 → Pad发送 CMD_FW_ACTIVATE
8. Stylus重启进入新固件
9. 若新固件启动失败 → 3秒后自动回滚至备份固件
```

---

## 9. 示例代码 (Sample Code)

### 9.1 读取触控笔事件 (Android Framework — C++ HAL层)

```cpp
// he_stylus_hal.cpp
// 在InputReader线程中处理触控笔原始数据

void HEStylusInputDevice::processStylusPacket(
        const he_stylus_packet_t* packet) {

    // 1. 校验同步字
    if (packet->sync != 0xAA) {
        ALOGE("HEStylus: Invalid sync byte 0x%02X", packet->sync);
        return;
    }

    // 2. 校验CRC
    uint16_t calc_crc = crc16_ccitt((uint8_t*)packet, 10);
    if (calc_crc != packet->crc16) {
        ALOGE("HEStylus: CRC mismatch, dropping packet");
        mCRCErrorCount++;
        return;
    }

    // 3. 解析坐标 (13-bit → 32-bit float)
    float x_mm = packet->x_coord * 0.025f;  // 0.025 mm/unit
    float y_mm = packet->y_coord * 0.025f;
    float pressure = (float)packet->pressure / 4095.0f;

    // 4. 解析倾斜 (7-bit signed → 角度)
    float tilt_degrees = sqrtf(
        powf(packet->tilt_x / 64.0f, 2) +
        powf(packet->tilt_y / 64.0f, 2)
    ) * 90.0f;

    float azimuth_degrees = atan2f(
        (float)packet->tilt_y,
        (float)packet->tilt_x
    ) * 180.0f / M_PI;

    // 5. 构造Android MotionEvent
    NotifyMotionArgs args;
    args.deviceId = mDeviceId;
    args.source = AINPUT_SOURCE_STYLUS;
    args.action = (pressure > 0.0f)
        ? AMOTION_EVENT_ACTION_MOVE
        : AMOTION_EVENT_ACTION_HOVER_MOVE;
    args.pointerCoords[0].setAxisValue(
        AMOTION_EVENT_AXIS_X, x_mm);
    args.pointerCoords[0].setAxisValue(
        AMOTION_EVENT_AXIS_Y, y_mm);
    args.pointerCoords[0].setAxisValue(
        AMOTION_EVENT_AXIS_PRESSURE, pressure);
    args.pointerCoords[0].setAxisValue(
        AMOTION_EVENT_AXIS_TILT, tilt_degrees);
    args.pointerCoords[0].setAxisValue(
        AMOTION_EVENT_AXIS_ORIENTATION, azimuth_degrees);
    args.pointerCoords[0].setAxisValue(
        AMOTION_EVENT_AXIS_TOOL_TYPE,
        AMOTION_EVENT_TOOL_TYPE_STYLUS);

    // 6. 笔迹预测 (降低感知延迟)
    if (mPredictionEnabled) {
        applyBezierPrediction(&args, mLastArgs);
    }

    // 7. 注入InputDispatcher
    getInputDispatcher().notifyMotion(&args);

    // 8. 保存用于下次预测
    memcpy(&mLastArgs, &args, sizeof(args));
}
```

### 9.2 读取压力曲线 (应用层 — Kotlin)

```kotlin
// Android App: 自定义绘图View
class StylusDrawingView(context: Context) : View(context) {

    private val paint = Paint().apply {
        isAntiAlias = true
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
    }

    // 压力-线宽映射 (可调整曲线)
    private val pressureToWidth = floatArrayOf(
        0.5f,  // pressure=0.0  → 0.5px (悬浮)
        1.0f,  // pressure=0.1  → 1.0px (极轻)
        2.0f,  // pressure=0.3  → 2.0px (轻写)
        4.0f,  // pressure=0.5  → 4.0px (正常)
        8.0f,  // pressure=0.7  → 8.0px (用力)
        12.0f  // pressure=1.0  → 12.0px (重压)
    )

    override fun onTouchEvent(event: MotionEvent): Boolean {
        if (event.getToolType(0) != MotionEvent.TOOL_TYPE_STYLUS) {
            return false // 忽略手指触控
        }

        val x = event.x
        val y = event.y
        val pressure = event.getAxisValue(MotionEvent.AXIS_PRESSURE)
        val tilt = event.getAxisValue(MotionEvent.AXIS_TILT)

        // 根据压力和倾斜动态设置笔触
        paint.strokeWidth = interpolatePressure(pressure) *
            (1.0f + tilt / 90.0f * 0.5f) // 倾斜加粗50%

        when (event.action) {
            MotionEvent.ACTION_DOWN -> {
                path.moveTo(x, y)
            }
            MotionEvent.ACTION_MOVE -> {
                path.lineTo(x, y)
                invalidate()
            }
            MotionEvent.ACTION_UP -> {
                path.lineTo(x, y)
                invalidate()
            }
        }
        return true
    }

    private fun interpolatePressure(pressure: Float): Float {
        // 使用Catmull-Rom样条插值
        val idx = (pressure * (pressureToWidth.size - 1)).toInt()
        val frac = (pressure * (pressureToWidth.size - 1)) - idx
        // ...插值计算
        return interpolatedWidth
    }

    override fun onDraw(canvas: Canvas) {
        canvas.drawPath(path, paint)
    }
}
```

### 9.3 BLE命令交互 (嵌入式端 — C)

```c
// he_stylus_ble_cmd.c
// 在笔端MCU (nRF52840) 上运行

he_stylus_status_t he_stylus_send_status(void) {
    uint8_t buf[16];
    uint16_t idx = 0;

    // 构造通知包
    buf[idx++] = 0xCC;           // Sync
    buf[idx++] = 0x04;           // EventID: RSP_STATUS
    buf[idx++] = 0x08;           // Data Length

    // 电量 (0-100%)
    buf[idx++] = (battery_get_percentage() & 0xFF);

    // 充电状态
    buf[idx++] = charger_is_connected() ? 0x01 : 0x00;

    // 温度 (摄氏度, signed)
    buf[idx++] = (int8_t)(mcu_get_temperature_celsius());

    // 压力传感器状态
    buf[idx++] = pressure_sensor_is_calibrated() ? 0x01 : 0x00;

    // 使用时间 (自上次充电起, 分钟, uint16)
    uint16_t usage_min = get_usage_minutes_since_charge();
    buf[idx++] = (usage_min >> 8) & 0xFF;
    buf[idx++] = usage_min & 0xFF;

    // 错误码
    buf[idx++] = get_last_error_code();
    buf[idx++] = 0x00; // Reserved

    // 发送BLE Notification
    return ble_notify(HE_STYLUS_STATUS_CHARACTERISTIC,
                      buf, idx);
}
```

---

## 10. 错误码表

| 错误码 | 名称 | 说明 |
|--------|------|------|
| 0x00 | ERR_NONE | 无错误 |
| 0x01 | ERR_CRC_FAIL | CRC校验失败 |
| 0x02 | ERR_BATT_LOW | 电量过低, 无法执行操作 |
| 0x03 | ERR_SENSOR_FAULT | 压力传感器故障 |
| 0x04 | ERR_OVERHEAT | 温度过高 (>60度) |
| 0x05 | ERR_BLE_DISCONNECTED | BLE连接断开 |
| 0x06 | ERR_FW_VERIFY_FAIL | 固件校验失败 |
| 0x07 | ERR_FW_ROLLBACK | 固件已回滚至备份版本 |
| 0x08 | ERR_CALIB_REQUIRED | 需要重新校准 |
| 0x09 | ERR_ES_CHANNEL_LOST | Active ES通道丢失 |
| 0x0A | ERR_BUTTON_STUCK | 按键卡住 (>30秒持续按下) |

---

## 11. 附录

### 11.1 CRC-16 计算参考

```c
// CCITT CRC-16, Polynomial: 0x1021, Initial: 0xFFFF
uint16_t crc16_ccitt(const uint8_t* data, size_t len) {
    uint16_t crc = 0xFFFF;
    for (size_t i = 0; i < len; i++) {
        crc ^= (uint16_t)(data[i] << 8);
        for (int j = 0; j < 8; j++) {
            if (crc & 0x8000) {
                crc = (crc << 1) ^ 0x1021;
            } else {
                crc <<= 1;
            }
        }
    }
    return crc;
}
```

### 11.2 笔尖更换指南

| 笔尖类型 | 料号 | 材质 | 手感 | 适用场景 |
|----------|------|------|------|----------|
| 标准笔尖 | HE-TIP-STD-01 | POM (Delrin) | 类似圆珠笔 | 通用日常使用 |
| 软笔尖 | HE-TIP-SOFT-01 | 导电硅胶 | 类似毡头笔, 有阻尼感 | 绘画专用 |
| 硬笔尖 | HE-TIP-HARD-01 | 陶瓷 | 类似钢笔, 高流畅度 | 快速书写 |

### 11.3 参考文档

- HE-RD-PAD-TOUCH-ILI7807S-DS: ILI7807S触控控制器数据手册
- HE-RD-STYLUS-HW-2NDGEN: HE Stylus Pen 2nd Gen硬件规格书
- HE-RD-STYLUS-FW-SPEC: HE Stylus Pen固件规格书
- Android Open Source Project: Input System Architecture
- Wacom Active ES Technology Overview (参考)

---

*本文档为晖境科技股份有限公司内部文件, 未经授权不得复制、分发或泄露。*
*HorizonEdge Technology Co., Ltd. - Internal*
