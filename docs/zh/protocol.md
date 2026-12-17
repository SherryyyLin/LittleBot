# Little Robot Lab V6.1 / 协议 6 扩展

ESP32-S3 是唯一的实机状态来源。蓝牙采用 Nordic UART Service；Mac 端 Chrome 的 Web Bluetooth 请求该服务并订阅通知。USB 采用 `usb_cdc.data`，Web Serial 打开 115200、DTR 有效。两者都不进入 REPL。每条消息是 ASCII 范围内的 UTF-8 JSON 加换行符，接收端按行拼接，不按一次读写切包。BLE 单片不超过 20 字节，单个上行请求不超过 480 字节。仅一个控制端持有会话。

| BLE | UUID |
|---|---|
| Service | `6e400001-b5a3-f393-e0a9-e50e24dcca9e` |
| RX：网页写入 | `6e400002-b5a3-f393-e0a9-e50e24dcca9e` |
| TX：设备通知 | `6e400003-b5a3-f393-e0a9-e50e24dcca9e` |

请求示例 `{"id":1,"op":"teach","action":"dance"}`。返回 `{"id":1,"ok":true}` 或 `{"id":1,"ok":false,"error":"busy"}`。成功接收命令不等于保存成功，以事件和 `state` 为准。动作键仅 `dance`、`think`、`nap`。

| op | 参数与效果 |
|---|---|
| `hello` / `status` | 返回 `version:6`、`state`。BLE 首次 `hello` 返回 `wave`，需两路先无遮挡再遮住单侧，20 秒内重试。USB 无需手势 |
| `ping` | 网页每 5 秒保活，20 秒无请求断开控制；`bye` 单向释放 |
| `mode` | `value` 为 `auto` 或 `manual` |
| `teach` / `guess` | 教学传 `action`；手动识别不传。等待回中然后首次移动起录 |
| `finish` / `cancel` | 完成本次或放弃；无效轨迹不保存 |
| `show` / `preview` | `action`，展示需要至少一份记忆；预览仅表演 |
| `correct` | `guess` 为最近识别编号，`action` 为正确类别，仍须通过示教质量检查 |
| `stop` / `resume` | 优先中止并锁住运动与声音，或恢复。接收端丢弃未发完的残行 |
| `mute` / `calibrate` | 静音传布尔 `value`；校准时应松开摇杆 |
| `undo` / `forget` / `clear` | 撤销最近成功示教、忘记 `action`、清空全部 |
| `read` | `kind:archive` 取全部样本，否则传 `action` 和 `index`（-1 融合，0 起单次）。按 `offset` 拉取，回复 `text,size,sum,offset` |
| `begin` / `write` / `restore` | 开始传 `size,sum`，随后逐个提交 `offset,text`，最后校验后整体替换。12 秒无新片段则取消 |

传输每次最多 192 个 ASCII 字符，总长最多 48000；每个连接串行传输一份数据。`sum` 为 Adler-32 小写 8 位十六进制。归档为 `{version:6,grid:16,samples:[[动作键,时长毫秒,帧十六进制],...]}`，包含全部原始记录，每类最多 12 条，共 36 条。每帧低字节时间、高字节时间、4 位 X 与 4 位 Y。轨迹查看接口则每点四位十六进制，前两位 X、后两位 Y，单位为 0.1 格。

## 主动通知

- `{"p":[-100,25]}`：归一化坐标乘 100，中心为 0，向右和向上为正。目标 20 Hz，拥堵时优先控制与事件。
- `t:state`：`phase,mode,action,face,hand,mute,counts,rev,health,faults,ready`。`hand` 0/1/2/3 对应无、左、右、双侧。`counts` 按跳舞、思考、打盹排列；版本号改变时重新获取记忆。
- `counts` 是原始记录数；新增 `groups` 为最大相似组、`selected` 为模型用样本。两者均为按上述动作顺序排列的三个下标数组，每类下标从 0 开始，直接对应 `read.index`。`selected` 长度达到 3 才能识别，最多为 8。`read.index=-1` 仅返回入选轨迹的融合结果。
- `learned` 表示样本已保存，`notice.code=retained` 表示最新样本暂未入选，并非存储失败。每次重新筛选所有组内关系，入选状态以最新 `state` 为准。
- `t:start` 开始记录；`learned` 已保存；`guess` 带猜测编号、类别或 null 及三项分数；`perform` 表演开始；`sound` 提示音；`notice` 提示或拒绝原因。
- 只对至少 3 例的类别执行受限 DTW 匹配；按原模型限制归一化 RMS、峰值与路径长度差，以 0.60 / 0.25 / 0.15 加权得到代价。取相似分最高的候选；网页显示的整数相似分大于 60 时直接识别，否则不识别。相似分为 `100/(1+代价²)` 四舍五入，不是概率。普通猜测绝不自动写入样本。

本地模拟通过同源 `POST /sim` 调用同一个 Python 状态机，虚拟设备只保存在服务器内存中，不访问真实硬件。麦克风识别尚未启用，将来可将浏览器识别结果映射到同一命令入口。
