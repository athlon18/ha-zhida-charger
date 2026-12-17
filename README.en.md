# Zhida Charger for Home Assistant

An unofficial Home Assistant custom integration for Zhida home EV chargers. It uses the official mobile app's cloud account API to query charger status, start or stop charging, and manage scheduled charging.

> This is an unofficial open-source project and is not affiliated with Zhida. The upstream API may change without notice. Use at your own risk.

## Features

- Charger status, online state, vehicle state of charge, and live charging metrics
- Start / stop charging
- Enable / disable scheduled charging
- Configure schedule start time, end time, and repeat mode (daily / once)
- Full schedule control through a Home Assistant service
- Automatic token management: response-header token refresh and password re-login when the token is near expiry or rejected
- No extra phone, Bluetooth bridge, or local gateway required

## Requirements

- Home Assistant 2024.6.0 or newer
- A Zhida account with a bound charger
- Internet access from Home Assistant

## Installation

### HACS (recommended)

1. Open HACS → **Integrations**.
2. Open the top-right menu and choose **Custom repositories**.
3. Add `https://github.com/athlon18/ha-zhida-charger` as an **Integration**.
4. Search for **Zhida Charger** and install it.
5. Restart Home Assistant.

### Manual

Copy `custom_components/zhida_charger` into your Home Assistant `custom_components/` directory and restart Home Assistant.

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **Zhida Charger**.
3. Enter your Zhida app phone number and password. The company code usually stays at its default value.
4. If multiple chargers are bound to the account, select the charger to add.

## Entities

| Entity | Type | Description |
| --- | --- | --- |
| `sensor.<charger>_status` | Sensor | Current charger status |
| `sensor.<charger>_soc` | Sensor | Vehicle state of charge (`%`, when provided) |
| `switch.<charger>_charging` | Switch | Start / stop charging |
| `switch.<charger>_reservation` | Switch | Enable / disable scheduled charging |
| `time.<charger>_start_time` | Time | Schedule start time |
| `time.<charger>_end_time` | Time | Schedule end time; `00:00` means charge until full |
| `select.<charger>_repeat` | Select | Repeat mode: `daily` or `once` |

## Service

### `zhida_charger.set_schedule`

Set the charging reservation. Omitted fields keep their current values.

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `start_time` | string | No | Start time in `HH:MM` format |
| `end_time` | string | No | End time in `HH:MM` format; `00:00` means charge until full |
| `enabled` | boolean | No | Enable or disable the reservation |
| `repeat` | string | No | `daily` or `once` |
| `charge_now` | boolean | No | Start charging immediately after saving, default `false` |

Example:

```yaml
service: zhida_charger.set_schedule
data:
  start_time: "22:00"
  end_time: "08:00"
  enabled: true
  repeat: daily
  charge_now: false
```

## Privacy and security

- The integration communicates only with the Zhida official cloud service.
- Credentials and tokens are stored only in the local Home Assistant config entry.
- No telemetry or third-party forwarding is included.
- Redact phone numbers, tokens, and device identifiers before posting logs or screenshots in public issues.

## Disclaimer

This project is not affiliated with Zhida. It relies on the cloud API used by the official mobile application, which may change at any time. Use at your own risk.

## License

MIT License. See [LICENSE](LICENSE).
