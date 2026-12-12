"""BLE transport and read-only parsing, reusable by a future Venus OS driver."""
import asyncio
from datetime import datetime
from bleak import BleakClient, BleakScanner

RX = 'a9da6040-0823-4995-94ec-9ce41ca28833'
TX = 'a73e9a10-628f-4494-a099-12efaf72258f'
STATES = {3: 'Kabel odłączony', 5: 'Pauza', 6: 'Auto gotowe', 7: 'Oczekiwanie', 8: 'Ładowanie', 12: 'Błąd ładowarki'}


class LineBuffer:
    def __init__(self):
        self.data = bytearray()

    def feed(self, chunk):
        self.data.extend(chunk)
        if len(self.data) > 16384:
            self.data.clear()
            raise ValueError('Przekroczony rozmiar ramki BLE')
        lines = []
        while b'\n' in self.data:
            raw, _, remaining = self.data.partition(b'\n')
            self.data[:] = remaining
            lines.append(raw.decode('ascii').strip())
        return lines


def parse_line(line):
    p = line.split(',')
    if p[:3] == ['$DATA', 'READ', 'AD']:
        if len(p) < 25 or any(not p[i] for i in (4, 7, 9, 11, 12, 13)):
            raise ValueError('Niepełna ramka telemetrii AD')
        state = int(p[7])
        power = int(p[11])
        if power < 0 or power > 50000:
            raise ValueError('Nieprawidłowa moc w ramce AD')
        return dict(state=STATES.get(state, f'Stan {state}'), state_code=state,
                    power=power, cp=int(p[4]) / 10, safe=int(p[12]) / 10,
                    user=int(p[13]) / 10, dpm=bool(int(p[9])), telemetry=True)
    if p[:3] == ['$EEP', 'READ', 'IDX'] and len(p) == 5:
        idx, raw = int(p[3]), int(p[4])
        return {174: {'user': raw / 10}, 156: {'safe': raw / 10},
                158: {'dpm_limit': raw / 10}, 178: {'dpm': bool(raw)}}.get(idx, {})
    return {}


class Session:
    def __init__(self, emit):
        self.emit = emit
        self.client = None
        self.pending = None
        self.lock = asyncio.Lock()
        self.buffer = LineBuffer()
        self.ready = False
        self.ceiling = None

    def log(self, text):
        self.emit('log', f'{datetime.now():%H:%M:%S}  {text}')

    def notification(self, sender, chunk):
        try:
            for line in self.buffer.feed(chunk):
                self.log('← ' + line)
                # Resolve matching responses independently of parsing telemetry.
                if self.pending:
                    prefix, future = self.pending
                    if not future.done() and (line.startswith(prefix) or line.startswith('$ERR,')):
                        future.set_result(line)
                try:
                    values = parse_line(line)
                    if values:
                        self.emit('data', values)
                except (ValueError, IndexError) as exc:
                    self.log('Pominięta błędna ramka: ' + str(exc))
        except (ValueError, UnicodeError) as exc:
            self.log('Błąd ramki: ' + str(exc))

    def disconnected(self, client):
        self.ready = False
        if self.pending and not self.pending[1].done():
            self.pending[1].set_exception(ConnectionError('Utracono połączenie BLE'))
        self.emit('connection', 'disconnected')

    async def command(self, text, prefix=None):
        async with self.lock:
            if not self.client or not self.client.is_connected:
                raise ConnectionError('Brak połączenia BLE')
            future = asyncio.get_running_loop().create_future()
            self.pending = (prefix or text + ',', future)
            self.log('→ ' + ('$BLE,AUTH,••••' if text.startswith('$BLE,AUTH,') else text))
            try:
                await asyncio.wait_for(self.client.write_gatt_char(RX, (text + '\n').encode('ascii'), response=True), 12)
                line = await asyncio.wait_for(future, 12)
                if line.startswith('$ERR,') or ',FAIL' in line:
                    raise RuntimeError('Ładowarka odrzuciła polecenie: ' + line)
                return line
            finally:
                self.pending = None
                if not future.done():
                    future.cancel()

    async def connect(self, address, pairing_pin, auth_pin):
        self.emit('connection', 'connecting')
        self.log('Wyszukiwanie ' + address)
        device = await BleakScanner.find_device_by_address(address, timeout=20)
        if device is None:
            raise ConnectionError('Nie wykryto ładowarki. Zamknij aplikację telefonu i sprawdź zasięg.')
        self.client = BleakClient(device, disconnected_callback=self.disconnected, timeout=30)
        await self.client.connect()
        # Windows needs an encrypted bond before the application AUTH command.
        import sys
        if sys.platform == 'win32':
            from winrt.windows.devices.enumeration import DeviceInformation, DevicePairingKinds, DevicePairingProtectionLevel
            info = await DeviceInformation.create_from_id_async(self.client._backend._requester.device_information.id)
            if not info.pairing.is_paired:
                custom = info.pairing.custom
                def requested(sender, args):
                    if args.pairing_kind == DevicePairingKinds.PROVIDE_PIN:
                        args.accept(pairing_pin)
                    elif args.pairing_kind == DevicePairingKinds.CONFIRM_ONLY:
                        args.accept()
                token = custom.add_pairing_requested(requested)
                try:
                    result = await custom.pair_with_protection_level_async(
                        DevicePairingKinds.PROVIDE_PIN | DevicePairingKinds.CONFIRM_ONLY,
                        DevicePairingProtectionLevel.ENCRYPTION)
                    if int(result.status) not in (0, 3):
                        raise RuntimeError(f'Nieudane parowanie Windows: {result.status}')
                finally:
                    custom.remove_pairing_requested(token)
        await self.client.start_notify(TX, self.notification)
        reply = await self.command('$BLE,AUTH,' + auth_pin, '$BLE,AUTH,')
        if reply != '$BLE,AUTH,OK':
            raise RuntimeError('Nieprawidłowa odpowiedź uwierzytelnienia')
        # This charger is rated for 32 A. Respect its reported safety limit.
        user = await self.command('$EEP,READ,IDX,174')
        safe = await self.command('$EEP,READ,IDX,156')
        initial_user = int(user.split(',')[4]) / 10
        self.ceiling = min(32.0, int(safe.split(',')[4]) / 10)
        if self.ceiling < 6 or self.ceiling > 32:
            raise RuntimeError('Niestandardowy limit. Dostępny tylko odczyt — wymaga weryfikacji.')
        await self.command('$EEP,READ,IDX,158')
        await self.command('$EEP,READ,IDX,178')
        await self.command('$DATA,READ,HS')
        await self.refresh()
        self.ready = True
        self.emit('ceiling', {'maximum': self.ceiling, 'current': initial_user})
        self.emit('connection', 'connected')

    async def refresh(self):
        return await self.command('$DATA,READ,AD')

    async def set_limit(self, amps):
        if not self.ready or self.ceiling is None:
            raise RuntimeError('Najpierw połącz i odczytaj limity')
        raw = round(amps * 10)
        if not 60 <= raw <= round(self.ceiling * 10):
            raise ValueError(f'Zakres tej sesji: 6–{self.ceiling:g} A')
        uncertain = None
        try:
            await self.command(f'$EEP,WRITE,IDX,174,{raw}', '$EEP,WRITE,')
        except (TimeoutError, RuntimeError) as exc:
            uncertain = str(exc) or 'Brak potwierdzenia zapisu'
            self.log('Sprawdzam odczytem wynik zapisu: ' + uncertain)
            # A late reply cannot be correlated reliably. Never resend a write.
        reply = await self.command('$EEP,READ,IDX,174')
        if int(reply.split(',')[4]) != raw:
            raise RuntimeError('Odczyt nie potwierdził żądanego limitu. Sprawdź bieżący pomiar i log.')
        await self.refresh()
        return f'Potwierdzony limit: {raw / 10:g} A' + (' (po odczycie kontrolnym)' if uncertain else '')

    async def charge(self, action):
        if not self.ready or action not in ('START', 'STOP'):
            raise RuntimeError('Brak gotowego połączenia')
        try:
            reply = await self.command(f'$CMD,CHARGE,{action},0', '$CMD,')
            self.log('Odpowiedź polecenia: ' + reply)
        except TimeoutError:
            self.log('Brak potwierdzenia START/STOP. Polecenia nie powtórzono; odczytuję stan.')
        await asyncio.sleep(2)
        await self.refresh()
        return 'Wysłano ' + action + '. Sprawdź stan i moc — odpowiedź komendy nie potwierdza przepływu energii.'

    async def close(self):
        self.ready = False
        if self.client:
            await self.client.disconnect()
            self.client = None
        self.emit('connection', 'disconnected')
