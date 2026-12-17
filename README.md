# Zhida Charger for Home Assistant

一个面向 Home Assistant 的非官方挚达（Zhida）家用充电桩集成，通过挚达官方移动应用使用的云端账号体系实现远程状态查询、充电启停和预约充电设置。

> 该项目是非官方开源项目，与挚达官方无关联。接口可能随官方服务更新而变化，请自行评估使用风险。

## 功能

- 查询充电桩状态、在线状态、车端电量及当前充电参数
- 开启 / 停止充电
- 开启 / 关闭预约充电
- 设置预约开始时间、结束时间和重复方式（每天 / 单次）
- 通过 HA 服务调用完整预约接口
- 自动管理登录 token：支持响应头滑动刷新，并在临期或失效时自动重新登录
- 不需要额外手机、蓝牙桥接或本地网关，Home Assistant 直接连接云端服务

## 工作原理

```text
挚达云端服务
    ↕  HTTPS / 账号密码登录
Home Assistant
    ├─ Zhida Charger 自定义集成
    ├─ 实体：状态 / 电量 / 充电开关 / 预约开关 / 时间 / 重复方式
    └─ 服务：zhida_charger.set_schedule
```

集成只维护一条云端会话，不会在 Home Assistant 之外运行第二套控制逻辑。

## 环境要求

- Home Assistant 2024.6.0 或更高版本
- 一个已绑定充电桩的挚达 App 账号
- Home Assistant 可以访问公网

## 安装

### 通过 HACS 安装（推荐）

1. 在 HACS 中打开“集成”页面。
2. 点击右上角菜单，选择“自定义存储库”。
3. 添加仓库地址：

   ```text
   https://github.com/athlon18/ha-zhida-charger
   ```

   类别选择 **Integration**。
4. 搜索 **Zhida Charger** 并安装。
5. 重启 Home Assistant。

### 手动安装

将本仓库中的 `custom_components/zhida_charger` 目录复制到 Home Assistant 配置目录下的 `custom_components/` 中，然后重启 Home Assistant。

最终目录结构应类似：

```text
config/
└── custom_components/
    └── zhida_charger/
        ├── __init__.py
        ├── api.py
        ├── config_flow.py
        ├── const.py
        ├── coordinator.py
        ├── manifest.json
        ├── select.py
        ├── sensor.py
        ├── services.yaml
        ├── strings.json
        ├── switch.py
        ├── time.py
        └── translations/
```

## 配置

1. 打开 **设置 → 设备与服务 → 添加集成**。
2. 搜索并选择 **Zhida Charger**。
3. 输入挚达 App 的手机号和登录密码。
   - “企业代码”通常保持默认即可。
4. 如果账号下绑定了多个充电桩，选择要接入的充电桩。
5. 完成后，Home Assistant 会自动创建对应设备和实体。

账号信息只保存在本机 Home Assistant 的配置条目中，不会上传到其他服务。

## 实体

| 实体 | 类型 | 说明 |
| --- | --- | --- |
| `sensor.<charger>_status` | 传感器 | 充电桩当前状态，例如空闲中、充电中、离线 |
| `sensor.<charger>_soc` | 传感器 | 车端电量百分比（云端未返回时显示未知） |
| `switch.<charger>_charging` | 开关 | 开始 / 停止充电 |
| `switch.<charger>_reservation` | 开关 | 开启 / 关闭预约充电 |
| `time.<charger>_start_time` | 时间 | 预约开始时间 |
| `time.<charger>_end_time` | 时间 | 预约结束时间；`00:00` 表示充满即止 |
| `select.<charger>_repeat` | 选择器 | 预约重复方式：每天 / 单次 |

状态传感器还会附带以下属性：

- `online`：设备是否在线
- `charging`：是否处于充电状态
- `reservation_on`：预约是否开启
- `start_time` / `end_time` / `repeat`
- `power` / `voltage` / `current` / `energy_kwh`
- `updated_at`：云端数据时间

## 服务

### `zhida_charger.set_schedule`

完整设置预约充电参数。未提供的字段会沿用当前充电桩上的设置。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `start_time` | string | 否 | 开始时间，格式 `HH:MM` |
| `end_time` | string | 否 | 结束时间，格式 `HH:MM`；`00:00` 表示充满即止 |
| `enabled` | boolean | 否 | 是否启用预约 |
| `repeat` | string | 否 | `daily` 或 `once` |
| `charge_now` | boolean | 否 | 保存后是否立即开始充电，默认 `false` |

示例：每天 22:00 到次日 08:00 预约充电。

```yaml
service: zhida_charger.set_schedule
data:
  start_time: "22:00"
  end_time: "08:00"
  enabled: true
  repeat: daily
  charge_now: false
```

## 自动化示例

下面示例在每天 21:50 检查并确保谷电预约处于开启状态：

```yaml
alias: 挚达充电桩谷电预约
triggers:
  - trigger: time
    at: "21:50:00"
actions:
  - action: zhida_charger.set_schedule
    data:
      start_time: "22:00"
      end_time: "08:00"
      enabled: true
      repeat: daily
      charge_now: false
mode: single
```

> 说明：如果充电桩本身已经设置好预约，不需要在 Home Assistant 重复下发；该自动化适合需要由 HA 统一管理预约参数的场景。

## Token 与自动续期

- 登录成功后，集成会保存云端返回的 token，并在请求头中使用。
- 云端响应头中如果返回新的 `Authorization`，集成会自动更新 token。
- token 临近过期或接口返回认证错误时，集成会使用配置条目中保存的账号密码自动重新登录。
- 不需要手动复制 token，也不需要定期修改配置。

## 故障排查

### 提示“账号或密码错误”

确认使用的是挚达 App 的登录手机号和密码。若账号平时使用短信验证码登录，请先在 App 中设置登录密码。

### 提示“没有找到已绑定的充电桩”

确认充电桩已绑定到该账号，并且当前账号可以在挚达 App 中看到设备。

### 提示“无法连接挚达云服务”

确认 Home Assistant 可以访问公网，并检查 DNS、代理或防火墙设置。

### 修改预约后提示“充电枪未连接”

部分情况下云端会先保存预约再返回业务提示。集成会在写入后重新读取充电桩状态；如果预约已实际生效，操作会视为成功，否则会返回错误。

### 需要更多日志

在 `configuration.yaml` 中启用调试日志：

```yaml
logger:
  logs:
    custom_components.zhida_charger: debug
```

提交 Issue 时请先移除日志中的手机号、令牌、设备编号等敏感信息。

## 隐私与安全

- 集成只与挚达官方云端服务通信。
- 账号密码和 token 仅保存在本机 Home Assistant 配置条目中。
- 集成不包含遥测、统计上报或第三方服务器转发。
- 请勿在公开 Issue、截图或日志中暴露手机号、token、设备编号等个人信息。

## 免责声明

本项目为个人开源项目，与挚达官方无任何关联。项目依赖官方移动应用所使用的云端接口，官方接口调整可能导致集成暂时不可用。使用本集成产生的任何风险由使用者自行承担。

## 开发

项目结构：

```text
custom_components/zhida_charger/
├── __init__.py       # 集成入口、服务注册
├── api.py            # 云端 API、登录和 token 管理
├── config_flow.py    # 配置流程
├── const.py          # 常量
├── coordinator.py    # 状态轮询与数据归一化
├── sensor.py         # 传感器实体
├── switch.py         # 充电与预约开关
├── select.py         # 预约重复方式
├── time.py           # 预约时间
├── manifest.json     # 集成清单
├── services.yaml     # 服务定义
└── translations/     # 多语言文案
```

本地检查：

```bash
python -m compileall custom_components/zhida_charger
```

## 许可证

MIT License。详见 [LICENSE](LICENSE)。
