# EasyWallbox Studio

Lokalny panel BLE dla Windows w stylu macOS. Uruchom `Uruchom.bat` albo `app.pyw`. Potrzebny jest Python 3.13 i biblioteki z `requirements.txt` (`python -m pip install -r requirements.txt`).

## Użycie

1. Zamknij aplikację easyWallbox na telefonie — ładowarka może obsługiwać tylko jednego klienta BLE jednocześnie.
2. Kliknij **Połącz**. Wpisz MAC oraz kody P: i A: z QR własnej ładowarki lub uzupełnij lokalny config.json na podstawie config.example.json. Pierwsze połączenie odczytuje nastawy i może potrwać około minuty.
3. Obserwuj stan, moc, napięcie Control Pilot i wykres. Napięcie CP nie jest napięciem zasilania 230 V.
4. Wpisz limit w amperach i wybierz **Zastosuj limit**. Panel sprawdzi go odczytem rejestru. Wartość na panelu pochodzi z odpowiedzi ładowarki.
5. **Start** i **Stop** wysyłają natywne polecenia. Po nich panel odczytuje stan. Na sprawdzonym firmware 1.2.66 natywny STOP uniemożliwia wznowienie tej samej sesji bez odpięcia i ponownego podłączenia kabla; dotyczy to także aplikacji producenta.

Zakres limitu wynosi **6–32 A**, z dodatkowym ograniczeniem do limitu bezpieczeństwa odczytanego z ładowarki, jeśli jest niższy niż 32 A. Bieżący limit użytkownika (np. 15,2 A) nie ogranicza już dostępnego zakresu. Po połączeniu pole edycji pokazuje aktualny limit; samo uruchomienie aplikacji nie zmienia prądu. Panel nie zmienia limitu bezpieczeństwa, DPM ani firmware.

Sterowanie jest nieaktywne do zakończenia połączenia, podczas operacji oraz gdy ostatnia telemetria jest starsza niż 20 s. Historyczne wartości po rozłączeniu są wyszarzone i opisane jako nieaktualne. Brak odpowiedzi na zapis nie powoduje ponownego wysłania zapisu.

Odczyt jest planowany co 5 s; rzeczywisty odstęp może się wydłużyć podczas komend lub oczekiwania na odpowiedź. Po utracie połączenia kliknij Połącz ponownie. Nie ma automatycznego ponawiania sterowania ani automatycznego wznowienia ładowania.

## Obserwacje do integracji Venus OS

Podfolder `logs` zawiera surową komunikację TXT i pomiary CSV z czasem. Kod uwierzytelnienia jest maskowany w logu poleceń. Plik config.json i folder logs są wyłączone z Git. Nie publikuj ich; zawierają dane własnej instalacji.

Przy obserwacji przydadzą się: żądany limit, limit potwierdzony, zmiana mocy po kilkunastu sekundach oraz zachowanie START/STOP przy podłączonym aucie. CSV nie zgaduje energii sesji ani niepotwierdzonych pól protokołu.

`ble_core.py` zawiera niezależną od interfejsu obsługę protokołu, którą można wykorzystać w sterowniku Venus OS. Część parowania w tym prototypie jest przygotowana dla Windows; BlueZ i D-Bus Victrona wymagają osobnej implementacji.

Mapowanie protokołu: https://github.com/mihaistana/easywallbox oraz https://github.com/paolofaz/Easywallbox---Esphome .

## Kup mi piwo 🍺

Jeśli projekt Ci się przydaje, możesz [postawić mi piwo przez PayPal](https://paypal.me/carlosgaros). Dzięki za wsparcie dalszego rozwoju!
