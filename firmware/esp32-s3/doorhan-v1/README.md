# Wokwi — GateOS DoorHan V1 (START / PED)

Навчальна схема: **ESP32 → 2 реле → імпульси як на START/PED DoorHan**.

Повна інструкція збірки в реалі: [`docs/DOORHAN_V1_WIRING.md`](../../../docs/DOORHAN_V1_WIRING.md).

## Файли

| Файл | Навіщо |
|------|--------|
| `diagram.json` | Розведення в Wokwi |
| `sketch.ino` | Демо: імпульси GPIO4 / GPIO5 |
| `wokwi.toml` | Метадані проєкту |

## Як відкрити в Wokwi

1. Зайдіть на [wokwi.com](https://wokwi.com) → New project → **ESP32-S3**.
2. Замініть вміст діаграми на `diagram.json` (або відкрийте цю папку через Wokwi VS Code / Cursor extension).
3. Вставте `sketch.ino` як код проєкту.
4. Start — побачите клацання реле і спалахи LED **START** / **PED**.

Альтернатива з CLI (якщо налаштований Wokwi extension): відкрити саме цю теку.

## Розпиновка (та сама, що в IRL)

| GPIO | Реле | DoorHan |
|------|------|---------|
| 4 | K1 IN | START |
| 5 | K2 IN | PED |
| 5V / GND | живлення котушок | — |

## Важливо: Wokwi ≠ DoorHan один-в-один

У симуляції LED на стороні контактів живляться через `COM ← 3V3`, щоб було видно імпульс.

**У реалі навпаки для DoorHan:**

- `COM` → **GND** плати приводу  
- `NO` → **START** або **PED**  
- Без +5 V / +3.3 V на входи DoorHan  

Тобто Wokwi показує **логіку ESP + реле**; колір/полярність LED — лише індикація.

## Що це не покриває

- Реальну PCB-SL DoorHan і AUX 24 V  
- MQTT / додаток GateOS (це Python Simulator + API)  
- Lab-прошивку ESP-IDF у `../main` (інші GPIO під датчики)
