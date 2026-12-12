import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ble_core import LineBuffer, parse_line, Session

AD = '$DATA,READ,AD,47,58,119,253,8,0,0,149,3427,320,152,1,0,0,1,0,0,937,0,13,23,23'

class ProtocolTests(unittest.TestCase):
    def test_fragmented_frames_and_trailing_partial(self):
        frames = LineBuffer()
        result = []
        source = ('$BLE,AUTH,OK\n' + AD + '\n$EEP,READ,IDX,174,152\npartial').encode()
        for offset in range(0, len(source), 8):
            result += frames.feed(source[offset:offset + 8])
        self.assertEqual(result, ['$BLE,AUTH,OK', AD, '$EEP,READ,IDX,174,152'])
        self.assertEqual(frames.data, b'partial')

    def test_live_sample_units(self):
        data = parse_line(AD)
        self.assertEqual(data['power'], 3427)
        self.assertEqual(data['user'], 15.2)
        self.assertEqual(data['safe'], 32)
        self.assertEqual(data['cp'], 5.8)
        self.assertFalse(data['dpm'])
        self.assertEqual(data['state'], 'Ładowanie')

    def test_missing_field_does_not_shift_indices(self):
        parts = AD.split(',')
        parts[11] = ''
        with self.assertRaises(ValueError):
            parse_line(','.join(parts))

    def test_registers_and_unknown_messages(self):
        self.assertEqual(parse_line('$EEP,READ,IDX,174,152'), {'user': 15.2})
        self.assertEqual(parse_line('$EEP,READ,IDX,178,0'), {'dpm': False})
        self.assertEqual(parse_line('$UNRECOGNIZED,1'), {})

class WriteTests(unittest.IsolatedAsyncioTestCase):
    async def test_32_amp_model_accepts_20_amp_request(self):
        session = Session(lambda *args: None)
        session.ready = True
        session.ceiling = 32
        calls = []
        async def command(text, prefix=None):
            calls.append(text)
            if text == '$EEP,READ,IDX,174':
                return '$EEP,READ,IDX,174,200'
            return '$EEP,WRITE,OK' if text.startswith('$EEP,WRITE') else AD
        session.command = command
        self.assertIn('Potwierdzony limit: 20 A', await session.set_limit(20))
        self.assertEqual(calls[0], '$EEP,WRITE,IDX,174,200')

    async def test_timeout_checks_readback_without_resending_write(self):
        session = Session(lambda *args: None)
        session.ready = True
        session.ceiling = 15.2
        calls = []
        async def command(text, prefix=None):
            calls.append(text)
            if text.startswith('$EEP,WRITE'):
                raise TimeoutError()
            if text == '$EEP,READ,IDX,174':
                return '$EEP,READ,IDX,174,100'
            return AD
        session.command = command
        result = await session.set_limit(10)
        self.assertIn('Potwierdzony limit: 10 A', result)
        self.assertEqual(sum(text.startswith('$EEP,WRITE') for text in calls), 1)
        self.assertEqual(calls[1], '$EEP,READ,IDX,174')

    async def test_over_limit_never_writes(self):
        session = Session(lambda *args: None)
        session.ready = True
        session.ceiling = 15.2
        with self.assertRaises(ValueError):
            await session.set_limit(32)

if __name__ == '__main__':
    unittest.main()
