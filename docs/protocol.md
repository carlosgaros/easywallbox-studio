# Protocol notes

| GATT role | UUID |
|---|---|
| Service | `331a36f5-2459-45ea-9d95-6142f0c4b307` |
| Command RX | `a9da6040-0823-4995-94ec-9ce41ca28833` |
| Reply TX / notifications | `a73e9a10-628f-4494-a099-12efaf72258f` |

Pair with encryption, subscribe to TX, then authenticate with `$BLE,AUTH,<A-field>\n`. Commands are LF-terminated ASCII. Notifications arrive in fragments and must be assembled up to LF. Commands are serialized; writes are not blindly retried.

Supported reads include `$DATA,READ,AD`, `$DATA,READ,HS`, `$EEP,READ,ST`, `$EEP,READ,MF` and EEPROM index reads. Current values use tenths of an ampere.

| EEPROM index | Meaning |
|---|---|
| 174 | User current limit |
| 156 | Safety current limit, read-only in this app |
| 158 | DPM threshold, read-only in this app |
| 178 | DPM flag, read-only in this app |

Only index 174 is written by the app. START and STOP use `$CMD,CHARGE,START,0` and `$CMD,CHARGE,STOP,0`. See the README before using STOP.
