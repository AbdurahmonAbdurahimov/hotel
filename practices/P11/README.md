# P11: Idempotentlik va qayta urinish

**Manba:** git commit `6d4213f`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
Javobi yo'qolgan bron so'rovini qayta yuborish xavfsiz bo'lishi kerak: ikkinchi bron yaratmasin va mehmonga o'z xonasi uchun 409 qaytarmasin.

## Nima qilindi
- Muammo: Mayaning qayta yuborgan so'rovi **o'z xonasi uchun** `409 Unavailable` olgan, chunki birinchi so'rov allaqachon bron qilgan edi.
- `Idempotency-Key` sarlavhasi qo'shildi. Kalit `idempotency_keys` jadvalida bron bilan **bitta tranzaksiyada** saqlanadi.
  - Xuddi shu kalit va xuddi shu body → o'sha bron qaytariladi.
  - Xuddi shu kalit, boshqa body → `422 IdempotencyKeyReused`.
  - Ikki so'rov kalitni bir vaqtda egallasa, unique violation tufayli faqat bittasi yutadi.
- `hotel_booking/api_retry.py`: `with_backoff` yordamchisi. Eksponensial kutish, **jitter** (tasodifiy kutish) va **deadline** bor.
- `docs/openapi.yaml` ga sarlavha va 422 javobi qo'shildi.
- `docs/adr-005-idempotent-booking.md`.

## Asosiy yangi yoki o'zgargan fayllar
`hotel_booking/reservations/idempotency.py`, `hotel_booking/api_retry.py`, `db/init.sql` (`idempotency_keys`), `docs/adr-005-idempotent-booking.md`

## Natija va tekshiruvlar
- 26 ta tekshiruv o'tadi (4 ta yangi test) va `lint-imports` 3 kept.
- 2026-12-11 da jonli tekshirildi: bir xil kalit ikki marta → o'sha bron; boshqa body bilan → 422.

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P11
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
P12 o'qishlarni replikaga yo'naltiradi.
