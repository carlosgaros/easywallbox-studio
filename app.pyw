import asyncio
import json
import sys
import csv
import queue
import threading
import time
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from ble_core import Session

BASE = Path(__file__).resolve().parent
ctk.set_appearance_mode('light')
ctk.set_default_color_theme('blue')
BG, CARD, TEXT, MUTED, BLUE = '#F5F5F7', '#FFFFFF', '#1D1D1F', '#767680', '#007AFF'


class App(ctk.CTk):
    def __init__(self, demo=False):
        super().__init__()
        self.demo = demo
        self.settings = {}
        settings_error = None
        try:
            settings_file = BASE / 'config.json'
            if settings_file.exists():
                self.settings = json.loads(settings_file.read_text(encoding='utf-8'))
                if not isinstance(self.settings, dict):
                    raise ValueError('Config must be a JSON object')
        except (OSError, ValueError) as exc:
            settings_error = str(exc)
            self.settings = {}
        self.title('EasyWallbox · Studio' + (' · DEMO' if demo else ''))
        self.geometry('1140x850')
        self.minsize(1000, 760)
        self.configure(fg_color=BG)
        self.events = queue.Queue()
        self.loop = asyncio.new_event_loop()
        self.session = None
        self.connected = False
        self.busy = False
        self.last_data = 0
        self.ceiling = None
        self.values = {}
        self.history = []
        self.closing = False
        logs = BASE / 'logs'
        logs.mkdir(exist_ok=True)
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        self.log_path = logs / f'{stamp}.txt'
        self.csv_file = (logs / f'{stamp}.csv').open('w', newline='', encoding='utf-8-sig')
        self.csv = csv.writer(self.csv_file, delimiter=';')
        self.csv.writerow(['czas', 'stan', 'stan_kod', 'moc_W', 'limit_A', 'limit_bezpieczenstwa_A', 'DPM', 'CP_V'])
        self.draw_ui()
        if settings_error:
            self.result.configure(text='Błąd config.json: ' + settings_error, text_color='#D44836')
        if demo:
            self.after(300, self.show_demo)
        else:
            threading.Thread(target=self.worker, daemon=True).start()
        self.after(150, self.process_events)
        self.protocol('WM_DELETE_WINDOW', self.on_close)

    def show_demo(self):
        self.events.put(('connection', 'connected'))
        self.events.put(('ceiling', {'maximum': 32, 'current': 24}))
        self.events.put(('data', dict(state='Ładowanie', state_code=8, power=5480,
                                     user=24, safe=32, cp=6.0, dpm=False, telemetry=True)))
        now = time.monotonic()
        self.history = [(now - 300 + i * 5, 5450 + (i % 7 - 3) * 20) for i in range(61)]
        self.events.put(('result', 'DEMO · dane przykładowe · brak połączenia BLE i sterowania'))
        self.after(5000, self.demo_tick)

    def demo_tick(self):
        if not self.closing:
            self.events.put(('data', dict(state='Ładowanie', state_code=8, power=5480,
                                         user=24, safe=32, cp=6.0, dpm=False, telemetry=True)))
            self.after(5000, self.demo_tick)

    def worker(self):
        asyncio.set_event_loop(self.loop)
        self.session = Session(lambda kind, data: self.events.put((kind, data)))
        self.loop.create_task(self.poll())
        self.loop.run_forever()

    async def poll(self):
        while True:
            await asyncio.sleep(5)
            if self.session and self.session.ready and not self.session.lock.locked():
                try:
                    await self.session.refresh()
                except Exception as exc:
                    self.events.put(('log', 'Błąd odczytu: ' + (str(exc) or type(exc).__name__)))

    def label(self, parent, text, size=13, color=TEXT, bold=False, **kwargs):
        return ctk.CTkLabel(parent, text=text, text_color=color,
                            font=ctk.CTkFont(family='Segoe UI', size=size, weight='bold' if bold else 'normal'), **kwargs)

    def card(self, parent, **kwargs):
        return ctk.CTkFrame(parent, fg_color=CARD, corner_radius=18, border_width=1, border_color='#E8E8ED', **kwargs)

    def button(self, parent, text, command, secondary=False, **kwargs):
        return ctk.CTkButton(parent, text=text, command=command, height=38, corner_radius=10,
                            fg_color='#EFEFF4' if secondary else BLUE,
                            hover_color='#E2E2E8' if secondary else '#0066D6',
                            text_color=TEXT if secondary else 'white', **kwargs)

    def draw_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        header = ctk.CTkFrame(self, fg_color='transparent')
        header.grid(row=0, column=0, sticky='ew', padx=30, pady=(22, 16))
        self.label(header, 'EasyWallbox', 28, bold=True).pack(side='left')
        self.label(header, 'STUDIO  /  BLE', 12, MUTED).pack(side='left', padx=18, pady=(9, 0))
        self.badge = self.label(header, '●  Rozłączono', 13, MUTED)
        self.badge.pack(side='right')

        connection = self.card(self)
        connection.grid(row=1, column=0, sticky='ew', padx=30, pady=(0, 16))
        self.label(connection, 'Połączenie z ładowarką', 14, bold=True).grid(row=0, column=0, columnspan=3, sticky='w', padx=20, pady=(14, 8))
        self.address = ctk.CTkEntry(connection, width=208, height=36, corner_radius=9)
        self.address.insert(0, str(self.settings.get('address', '')))
        self.address.grid(row=1, column=0, padx=(20, 10), pady=(0, 16))
        self.pair_pin = ctk.CTkEntry(connection, width=104, height=36, show='•', placeholder_text='PIN parowania')
        self.pair_pin.insert(0, str(self.settings.get('pairing_pin', '')))
        self.pair_pin.grid(row=1, column=1, padx=(0, 10), pady=(0, 16))
        self.auth_pin = ctk.CTkEntry(connection, width=104, height=36, show='•', placeholder_text='Kod BLE')
        self.auth_pin.insert(0, str(self.settings.get('auth_pin', '')))
        self.auth_pin.grid(row=1, column=2, padx=(0, 10), pady=(0, 16))
        self.label(connection, 'easyWallbox  ·  odczyt co 5 s', 12, MUTED).grid(row=1, column=3, sticky='w', padx=8, pady=(0, 16))
        connection.grid_columnconfigure(3, weight=1)
        self.connect_button = self.button(connection, 'Połącz', self.toggle_connection, width=112)
        self.connect_button.grid(row=1, column=4, padx=20, pady=(0, 16))

        main = ctk.CTkFrame(self, fg_color='transparent')
        main.grid(row=2, column=0, sticky='nsew', padx=30)
        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=0)
        main.grid_rowconfigure(1, weight=1)
        tiles = ctk.CTkFrame(main, fg_color='transparent')
        tiles.grid(row=0, column=0, sticky='ew', padx=(0, 16), pady=(0, 16))
        self.tiles = {}
        for i, (key, title) in enumerate([('state', 'STAN ŁADOWARKI'), ('power', 'MOC ŁADOWANIA'), ('cp', 'CONTROL PILOT')]):
            tiles.grid_columnconfigure(i, weight=1, uniform='tile')
            tile = self.card(tiles)
            tile.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 8, 0), ipady=12)
            self.label(tile, title, 10, MUTED, bold=True).pack(anchor='w', padx=15, pady=(8, 12))
            value = self.label(tile, '—', 20 if key == 'state' else 28, bold=True)
            value.pack(anchor='w', padx=15)
            self.tiles[key] = value

        chart = self.card(main)
        chart.grid(row=1, column=0, sticky='nsew', padx=(0, 16), pady=(0, 16))
        self.label(chart, 'Moc w czasie', 15, bold=True).pack(anchor='w', padx=20, pady=(16, 0))
        self.chart_subtitle = self.label(chart, 'Ostatnie 10 minut · dane po połączeniu', 12, MUTED)
        self.chart_subtitle.pack(anchor='w', padx=20, pady=(3, 5))
        self.canvas = tk.Canvas(chart, bg=CARD, highlightthickness=0, height=190)
        self.canvas.pack(fill='both', expand=True, padx=12, pady=(0, 10))
        self.canvas.bind('<Configure>', lambda event: self.draw_chart())

        control = self.card(main, width=290)
        control.grid(row=0, column=1, rowspan=2, sticky='nsew', pady=(0, 16))
        self.label(control, 'Sterowanie', 18, bold=True).pack(anchor='w', padx=20, pady=(18, 8))
        self.label(control, 'Limit użytkownika', 13, MUTED).pack(anchor='w', padx=20)
        self.limit_value = self.label(control, '— A  — kW', 25, bold=True)
        self.limit_value.pack(anchor='w', padx=20, pady=(2, 0))
        self.limit_var = tk.StringVar()
        self.limit_entry = ctk.CTkEntry(control, width=240, height=38, placeholder_text='Nowy limit w A, np. 10,0', textvariable=self.limit_var)
        self.limit_entry.pack(padx=20, pady=(8, 8))
        self.limit_preview = self.label(control, '— A  — kW · przy 230 V', 12, MUTED)
        self.limit_preview.pack(anchor='w', padx=20, pady=(0, 8))
        self.limit_var.trace_add('write', self.update_limit_preview)
        self.apply_button = self.button(control, 'Zastosuj limit', self.apply_limit, width=240)
        self.apply_button.pack(padx=20)
        self.range_label = self.label(control, 'Zakres ustalany po odczycie', 11, MUTED)
        self.range_label.pack(anchor='w', padx=20, pady=(5, 10))
        row = ctk.CTkFrame(control, fg_color='transparent')
        row.pack(padx=20, fill='x')
        self.start_button = self.button(row, '▶  Start', lambda: self.charge('START'), width=115)
        self.start_button.pack(side='left')
        self.stop_button = self.button(row, '■  Stop', lambda: self.charge('STOP'), secondary=True, width=115)
        self.stop_button.pack(side='right')
        self.settings = self.label(control, 'Bezpieczeństwo: — A\nDPM: —', 12, MUTED, justify='left')
        self.settings.pack(anchor='w', padx=20, pady=10)
        self.label(control, 'STOP może wymagać odpięcia kabla,\naby wznowić sesję. DPM pozostaje\nbez zmian.', 11, MUTED, justify='left').pack(anchor='w', padx=20, pady=(0, 12))

        bottom = self.card(self)
        bottom.grid(row=3, column=0, sticky='ew', padx=30, pady=(0, 12))
        self.result = self.label(bottom, 'Gotowy do połączenia. Zamknij aplikację ładowarki na telefonie.', 12, MUTED, anchor='w', wraplength=1000)
        self.result.pack(fill='x', padx=18, pady=(10, 5))
        self.log_widget = ctk.CTkTextbox(bottom, height=108, fg_color='#FAFAFC', text_color='#50505A', corner_radius=10, font=('Consolas', 11))
        self.log_widget.pack(fill='x', padx=12, pady=(0, 10))
        self.log_widget.configure(state='disabled')
        foot = ctk.CTkFrame(self, fg_color='transparent')
        foot.grid(row=4, column=0, sticky='ew', padx=32, pady=(0, 12))
        self.freshness = self.label(foot, 'Brak pomiarów', 11, MUTED)
        self.freshness.pack(side='left')
        self.label(foot, 'Log TXT + CSV zapisuje się automatycznie w folderze logs', 11, MUTED).pack(side='right')
        self.update_controls()

    def submit(self, coroutine, connecting=False):
        self.busy = True
        self.update_controls()
        async def run():
            try:
                result = await coroutine
                if result:
                    self.events.put(('result', result))
            except Exception as exc:
                self.events.put(('error', str(exc) or type(exc).__name__))
                if connecting:
                    await self.session.close()
            finally:
                self.events.put(('done', None))
        asyncio.run_coroutine_threadsafe(run(), self.loop)

    def toggle_connection(self):
        if not self.session:
            return
        if self.connected:
            self.submit(self.session.close())
        else:
            address = self.address.get().strip().upper()
            import re
            if not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}', address):
                self.result.configure(text='Adres MAC musi zawierać 6 par znaków szesnastkowych.', text_color='#D44836')
                return
            self.last_data = 0
            self.history.clear()
            self.values.clear()
            self.ceiling = None
            self.limit_value.configure(text='— A  — kW')
            self.settings.configure(text='Bezpieczeństwo: — A\nDPM: —')
            for widget in self.tiles.values():
                widget.configure(text='—', text_color=TEXT)
            self.submit(self.session.connect(address, self.pair_pin.get(), self.auth_pin.get()), connecting=True)

    def update_limit_preview(self, *args):
        try:
            import math
            amps = float(self.limit_var.get().strip().replace(',', '.'))
            if not math.isfinite(amps) or amps < 0:
                raise ValueError()
            self.limit_preview.configure(text=f'{amps:g} A  {amps * 0.23:.2f} kW · przy 230 V')
        except ValueError:
            self.limit_preview.configure(text='— A  — kW · przy 230 V')

    def apply_limit(self):
        try:
            amps = float(self.limit_entry.get().strip().replace(',', '.'))
            if not self.ceiling or not 6 <= amps <= self.ceiling:
                raise ValueError()
        except ValueError:
            self.result.configure(text=f'Wpisz limit od 6 do {self.ceiling or "—"} A.', text_color='#D44836')
            return
        self.result.configure(text='Zapisuję limit i sprawdzam odczyt potwierdzający…', text_color=MUTED)
        self.submit(self.session.set_limit(amps))

    def charge(self, action):
        if action == 'STOP' and not messagebox.askyesno('Zatrzymanie ładowania', 'Wysłać STOP? Na niektórych easyWallbox wznowienie tej samej sesji wymaga odpięcia i ponownego podłączenia kabla.'):
            return
        self.result.configure(text='Wysyłam ' + action + ' i sprawdzam stan…', text_color=MUTED)
        self.submit(self.session.charge(action))

    def update_controls(self):
        fresh = self.last_data > 0 and time.monotonic() - self.last_data < 20
        enabled = 'normal' if self.connected and fresh and not self.busy and not self.demo else 'disabled'
        for widget in (self.apply_button, self.start_button, self.stop_button, self.limit_entry):
            widget.configure(state=enabled)
        self.connect_button.configure(state='disabled' if self.busy or self.demo else 'normal', text='Rozłącz' if self.connected else 'Połącz')
        for entry in (self.address, self.pair_pin, self.auth_pin):
            entry.configure(state='disabled' if self.connected or self.busy or self.demo else 'normal')

    def process_events(self):
        if self.closing:
            return
        for _ in range(100):
            try:
                kind, data = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == 'log':
                with self.log_path.open('a', encoding='utf-8') as file:
                    file.write(data + '\n')
                self.log_widget.configure(state='normal')
                self.log_widget.insert('end', data + '\n')
                if int(self.log_widget.index('end-1c').split('.')[0]) > 1200:
                    self.log_widget.delete('1.0', '200.0')
                self.log_widget.see('end')
                self.log_widget.configure(state='disabled')
            elif kind in ('result', 'error'):
                self.result.configure(text=data, text_color='#D44836' if kind == 'error' else '#24834D')
            elif kind == 'done':
                self.busy = False
            elif kind == 'connection':
                self.connected = data == 'connected'
                labels = {'connecting': ('●  Łączenie…', MUTED), 'connected': ('●  Połączono przez BLE', '#24834D'), 'disconnected': ('●  Rozłączono', MUTED)}
                text, color = labels[data]
                self.badge.configure(text=text, text_color=color)
                if data == 'connected':
                    self.result.configure(text='Połączono. Monitoring aktywny; sterowanie gotowe.', text_color='#24834D')
                elif data == 'disconnected':
                    for widget in self.tiles.values():
                        widget.configure(text_color=MUTED)
            elif kind == 'ceiling':
                self.ceiling = data['maximum']
                self.range_label.configure(text=f'Zakres: 6–{self.ceiling:g} A · zgodnie z limitem ładowarki')
                self.limit_entry.delete(0, 'end')
                self.limit_entry.insert(0, f'{data["current"]:g}')
            elif kind == 'data':
                self.values.update(data)
                v = self.values
                if 'user' in v:
                    self.limit_value.configure(text=f'{v["user"]:g} A  {v["user"] * 0.23:.2f} kW')
                safe = f'{v["safe"]:g} A  {v["safe"] * 0.23:.2f} kW' if 'safe' in v else '—'
                dpm = ('Włączone' if v['dpm'] else 'Wyłączone') if 'dpm' in v else '—'
                self.settings.configure(text=f'Bezpieczeństwo: {safe}\nDPM: {dpm}')
                if data.get('telemetry'):
                    self.last_data = time.monotonic()
                    self.tiles['state'].configure(text=v['state'], text_color=TEXT)
                    self.tiles['power'].configure(text=f'{v["power"] / 1000:.2f} kW', text_color=BLUE)
                    self.tiles['cp'].configure(text=f'{v["cp"]:.1f} V', text_color=TEXT)
                    self.history.append((self.last_data, v['power']))
                    self.history = [(t, p) for t, p in self.history if t >= self.last_data - 600]
                    self.csv.writerow([datetime.now().astimezone().isoformat(), v['state'], v['state_code'], v['power'], v['user'], v['safe'], int(v['dpm']), v['cp']])
                    self.csv_file.flush()
                    self.draw_chart()
        if self.last_data:
            age = int(time.monotonic() - self.last_data)
            fresh = self.connected and age < 20
            self.freshness.configure(text=f'Ostatni pomiar: {age} s temu' + ('' if fresh else ' · DANE NIEAKTUALNE'), text_color=MUTED if fresh else '#D44836')
            if not fresh:
                for widget in self.tiles.values():
                    widget.configure(text_color=MUTED)
        self.update_controls()
        if self.demo:
            self.badge.configure(text='●  DEMO · dane przykładowe', text_color=BLUE)
        self.after(150, self.process_events)

    def draw_chart(self):
        c = self.canvas
        c.delete('all')
        w, h = c.winfo_width(), c.winfo_height()
        if w < 60 or h < 60:
            return
        left, top, right, bottom = 45, 16, w - 20, h - 28
        max_w = max(4000, max((p for _, p in self.history), default=0) * 1.15)
        for i in range(4):
            y = bottom - (bottom - top) * i / 3
            c.create_line(left, y, right, y, fill='#ECECF1')
            c.create_text(left - 8, y, anchor='e', text=f'{max_w * i / 3000:.1f}', fill=MUTED, font=('Segoe UI', 9))
        c.create_text(8, 8, anchor='w', text='kW', fill=MUTED, font=('Segoe UI', 9))
        c.create_text(left, h - 10, anchor='w', text='−10 min', fill=MUTED, font=('Segoe UI', 9))
        c.create_text(right, h - 10, anchor='e', text='teraz', fill=MUTED, font=('Segoe UI', 9))
        if not self.history:
            c.create_text((left + right) / 2, (top + bottom) / 2, text='Połącz ładowarkę, aby zobaczyć wykres', fill=MUTED, font=('Segoe UI', 12))
            return
        now = time.monotonic()
        points = [(left + (t - now + 600) / 600 * (right - left), bottom - p / max_w * (bottom - top)) for t, p in self.history]
        if len(points) > 1:
            flat = [coordinate for pair in points for coordinate in pair]
            c.create_polygon(points[0][0], bottom, *flat, points[-1][0], bottom, fill='#EAF3FF', outline='')
            c.create_line(*flat, fill=BLUE, width=2.5)
        x, y = points[-1]
        c.create_oval(x - 3, y - 3, x + 3, y + 3, fill=BLUE, outline=CARD)

    def on_close(self):
        if self.busy:
            self.result.configure(text='Trwa operacja BLE. Poczekaj na jej wynik przed zamknięciem.', text_color=MUTED)
            return
        self.closing = True
        async def shutdown():
            await self.session.close()
        if self.session:
            future = asyncio.run_coroutine_threadsafe(shutdown(), self.loop)
            def finish():
                if not future.done():
                    self.after(100, finish)
                    return
                self.csv_file.close()
                self.loop.call_soon_threadsafe(self.loop.stop)
                self.destroy()
            finish()
        else:
            self.destroy()


if __name__ == '__main__':
    App(demo='--demo' in sys.argv).mainloop()
