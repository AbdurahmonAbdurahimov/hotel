# P06: Modulli monolit va arxitektura chegaralari

**Manba:** git commit `0b8142e`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
Bitta ilova ichida to'rtta modul yaratish va modullar bir-birining ichki kodiga kirmasligini avtomatik tekshirish.

## Nima qilindi
- `hotel_booking` ni to'rtta paketga bo'ldik: `rooms`, `reservations`, `payments`, `notifications`.
- Har bir paketda **public** shartnoma (`__init__.py`) va **internal** kod (`internal.py`) bor. Faqat `main.py` `.internal` ni import qiladi.
- `pyproject.toml` (import-linter) va `test_architecture.py` da 3 ta chegara qoidasini yozdik:
  1. `reservations` boshqa modullarning faqat public qismini ishlatadi.
  2. `rooms` hech qaysi modulga bog'liq emas.
  3. `payments` va `notifications` `reservations` ga bog'liq emas.
- Qoidani **ataylab buzib** ko'rdik: `booking.py` ga `notifications.internal` importi qo'shilganda test darhol yiqildi. Keyin qaytarib oldik.
- `docs/adr-001-modular-monolith.md`: nega mikroservis emas, modulli monolit tanlanganini yozdik.

## Asosiy yangi yoki o'zgargan fayllar
`hotel_booking/rooms/`, `reservations/`, `payments/`, `notifications/`, `pyproject.toml`, `test_architecture.py`, `docs/adr-001-modular-monolith.md`

## Natija va tekshiruvlar
- 11 ta tekshiruv o'tadi: 8 ta xatti-harakat testi va 3 ta arxitektura testi.
- `lint-imports`: 3 kept, 0 broken.
- Demo 9 qator, `--race` hali 2 ta bron.

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P06
python -m unittest discover -p 'test_*.py'
```

```bash
lint-imports
```

```bash
python main.py --demo
```

```bash
python main.py --race
```

## Keyingi qadam
P07 da HTTP API va haqiqiy ma'lumotlar bazasi (PostgreSQL) qo'shiladi.
