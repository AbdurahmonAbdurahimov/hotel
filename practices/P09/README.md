# P09: Poyga xatosini ma'lumotlar bazasida tuzatish

**Manba:** git commit `6f019fa`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
P03 dan beri bor ikki marta bron qilish xatosini HTTP orqali takrorlash, uni tushuntirish va PostgreSQL darajasida tuzatish.

## Nima qilindi
- `tools/race_http.py`: ikkita `POST /reservations` ni bir vaqtda yuboradi. Tuzatishdan oldin ikkalasi ham 201 olgan.
- `docs/interleaving.md`:
  - 8 qadamli jadval: ikkala tranzaksiya `SELECT count(*)` → 0 ni o'qiydi, keyin ikkalasi ham `INSERT` qiladi.
  - Anomaliya nomi: **write skew**.
  - `SELECT ... FOR UPDATE` nega yordam bermaydi: hali yo'q qatorni qulflab bo'lmaydi.
  - 4 ta yechim solishtirildi: in-process lock, guard row'da `FOR UPDATE`, optimistic versiya, exclusion constraint.
- **Tanlov: exclusion constraint** `reservations_no_overlap` (`db/init.sql`). U bir xil xona va ustma-ust tushadigan `daterange` ni taqiqlaydi.
- Oldindagi tekshiruv ham qoldirildi. Constraint xatosi `OverlapRejected` ga, u esa `409 Unavailable` ga aylanadi.
- Bron raqamlari endi sequence'dan olinadi, qatorlarni sanab emas.
- `docs/adr-003-booking-concurrency.md`: 4 ta rad etilgan variant va qachon qayta ko'rib chiqish kerakligi.

## Asosiy yangi yoki o'zgargan fayllar
`db/init.sql`, `tools/race_http.py`, `docs/interleaving.md`, `docs/adr-003-booking-concurrency.md`, `hotel_booking/reservations/internal.py`

## Natija va tekshiruvlar
- 19 ta tekshiruv o'tadi va `lint-imports` 3 kept.
- `python main.py --race`: endi **1** ta bron ("Only one guest has R7.").
- Demo 9 qator, o'zgarmagan.

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P09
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
P10 da email yuborish bron so'rovini sekinlashtirmasligi kerak.
