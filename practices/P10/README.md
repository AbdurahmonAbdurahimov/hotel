# P10: Asinxron xabarlar va chegaralangan navbat

**Manba:** git commit `94b806f`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
Sekin email (1 soniya) bron so'rovini kutib turmasligi kerak, lekin xotira ham cheksiz o'smasligi kerak.

## Nima qilindi
- Muammoni o'lchadik: `HOTEL_EMAIL_SECONDS=1` bilan 30 ta bron ~30 soniya olgan.
- `tools/burst.py`: bir vaqtda ko'p bron yuboradi.
- `QueuedNotificationSender`: **chegaralangan navbat** (sig'imi 10) va 1 ta fon worker.
  - Navbat to'lsa `put_nowait` darhol rad etadi va `notificationsRejected` ni oshiradi. Bron baribir muvaffaqiyatli bo'ladi.
- `GET /stats` ga navbat hisoblagichlari qo'shildi: accepted, rejected, completed, queued.
- Ctrl+C bilan to'xtatilganda `close(drain=True)` navbatdagi hamma xat yuborilguncha kutadi.
- `docs/queue-trace.md`: o'lchovlar, cheklanmagan navbat nega yomonligi va bu dizayn hali nimani yo'qotadi (`kill -9` da navbatdagi xatlar).
- `docs/adr-004-notification-concurrency.md`: 7 ta rad etilgan model (navbatsiz, cheklanmagan navbat, actor, reactive pipeline, fork–join, structured concurrency, STM).

## Asosiy yangi yoki o'zgargan fayllar
`hotel_booking/notifications/internal.py`, `tools/burst.py`, `docs/queue-trace.md`, `docs/adr-004-notification-concurrency.md`

## Natija va tekshiruvlar
- 22 ta tekshiruv o'tadi (3 ta yangi navbat testi) va `lint-imports` 3 kept.
- 30 ta bron millisoniyalarda tugaydi. Ortiqcha xatlar rad etiladi va hisoblanadi.

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P10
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

Docker kerak bo'lgan qismlar (API, PostgreSQL) uchun avval loyiha ildizidagi konteynerlarni to'xtating, chunki portlar bir xil. Bu versiyada PostgreSQL kompyuterning `5432` portini ishlatadi, shuning uchun u yerda boshqa PostgreSQL ishlayotgan bo'lsa, uni ham to'xtating:

```bash
docker compose down
```

Keyin shu papkada ishga tushiring:

```bash
docker compose up -d --wait
```

```bash
python main.py
```

## Keyingi qadam
Xotiradagi navbat `kill -9` da xatlarni yo'qotadi. Buni P12c dagi outbox tuzatadi.
