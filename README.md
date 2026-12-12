# EasyWallbox Studio

A Windows desktop monitor and controller for easyWallbox EV chargers over Bluetooth Low Energy. A light, macOS-inspired interface shows live charging power, state, current limits and a ten-minute power chart.

[Polska instrukcja](README.pl.md) · [License](LICENSE) · [Protocol notes](docs/protocol.md)

![EasyWallbox Studio demo](docs/studio-demo.jpg)

*The screenshot uses synthetic demo data. Demo mode never opens a BLE connection or sends charging commands.*

## Features

- Direct BLE connection with encrypted Windows pairing and separate application authentication.
- Live state, power and Control Pilot voltage, with automatic polling and stale-data indication.
- Set charging current from 6 A up to the charger's safety limit, capped at 32 A. Each change is verified by reading the register back.
- Current limits also displayed as approximate kW at 230 V.
- Native START/STOP commands, automatic TXT/CSV logging and a ten-minute power chart.
- Offline demo mode for previewing the interface without hardware.

## Requirements and installation

Tested with Windows, Python 3.13, easyWallbox firmware **1.2.66**, Bleak 3.1.0 and CustomTkinter 6.0.0. Other firmware versions and operating systems have not been hardware-tested.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item config.example.json config.json
```

Edit `config.json` with the charger's Bluetooth MAC and the two codes from its identification QR:

| Setting | QR field | Purpose |
|---|---|---|
| `address` | Bluetooth scanner | Charger MAC address |
| `pairing_pin` | `P:` | Operating-system pairing |
| `auth_pin` | `A:` | Application-level BLE authentication |

Keep both PINs as JSON strings to preserve leading zeroes. Alternatively, leave out `config.json` and enter the values directly in the app. Configuration and logs are ignored by Git.

```powershell
.venv\Scripts\pythonw.exe app.pyw
```

`Uruchom.bat` is a convenience launcher when Python and the dependencies are installed in the default environment. Disconnect the manufacturer's phone app and any Venus OS BLE driver before connecting: simultaneous controllers can interfere.

For a preview without a charger:

```powershell
.venv\Scripts\python.exe app.pyw --demo
```

## Important START/STOP limitation

On the tested **1.2.66** firmware, native STOP ends charging in a way that native START cannot resume until the vehicle cable is disconnected and reconnected. The manufacturer's app has the same behavior on the tested unit. The app asks before STOP and reports the observed state after commands; an echoed command is not proof of charging.

No FORCE START command has been verified. This app does not change DPM, hardware safety settings or firmware. Control Pilot voltage is a signalling voltage, not the mains or traction-battery voltage.

## Logs and tests

Each run creates `logs/<timestamp>.txt` and `.csv`. BLE authentication commands are masked, but other logs contain charger and session data; review before sharing.

```powershell
python -m unittest discover -s tests -v
```

Tests cover fragmented BLE frames, telemetry parsing, current bounds and readback after an uncertain write. Hardware verification confirmed pairing, authentication, monitoring and current-limit changes. This is a community prototype, not a certified charging controller.

## Related project

The companion [dbus-easywallbox](https://github.com/carlosgaros/dbus-easywallbox) driver exposes the charger in the original Victron Venus OS EV menu and adds L3-only solar-surplus regulation. Use one BLE controller at a time.

## Support the project

If this project helps you, you can [🍺 buy me a beer](https://paypal.me/carlosgaros) via PayPal. Thank you for supporting further development!

## Acknowledgements

Protocol research: [mihaistana/easywallbox](https://github.com/mihaistana/easywallbox) and [paolofaz/Easywallbox---Esphome](https://github.com/paolofaz/Easywallbox---Esphome). See [NOTICE](NOTICE).
