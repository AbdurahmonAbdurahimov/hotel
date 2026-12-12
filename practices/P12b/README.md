# P12b: Ikki bazada two-phase commit (2PC)

**Manba:** git commit `4b75ac0`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
Bron (hotel bazasi) va depozit (payments bazasi) **ikkalasida ham yoki hech birida** saqlanishi kerak.

## Nima qilindi
- Uchinchi PostgreSQL qo'shildi: `payments` (`db/payments.sql`, `accounts` va `charges`). Uchala serverda `max_prepared_transactions=10`.
- Bron qilishda depozit olinadi: kechasiga 120 EUR. Pul yetmasa → `402 DepositDeclined`; payments ishlamasa → `503`.
- `hotel_booking/api_commit.py`: **two-phase commit**.
  1. Ikkala bazada `PREPARE TRANSACTION` ("va'da").
  2. Koordinator qarorni `decisions` jadvaliga yozadi.
  3. Ikkala bazada `COMMIT PREPARED`.
- `tools/commit_cost.py` va `docs/two-phase-cost.md`: narxi. Ketma-ket commit 0,8 ms, 2PC esa 1,4 ms (diskka 5 marta yoziladi, 2 emas).
- `docs/two-databases.md`: koordinator bosqichlar orasida o'ldirildi. Tayyorlangan tranzaksiyalar qulfni ushlab qoldi (**blocking window**) va ular `decisions` ga qarab qo'lda tugatildi.
- `docs/adr-007-two-phase-commit.md`. Kontrakt versiyasi 1.5.0.

## Asosiy yangi yoki o'zgargan fayllar
`db/payments.sql`, `hotel_booking/api_commit.py`, `hotel_booking/payments/internal.py`, `test_commit.py`, `tools/commit_cost.py`, `docs/two-databases.md`, `docs/two-phase-cost.md`, `docs/adr-007-two-phase-commit.md`

## Natija va tekshiruvlar
- 34 ta tekshiruv o'tadi va `lint-imports` 3 kept.
- 2PC ishlaydi, lekin bloklash oynasi xavfli va tashqi karta kompaniyasi `PREPARE TRANSACTION` ni bilmaydi. Shuning uchun P12c uni olib tashlaydi (`api_commit.py`, `commit_cost.py` va `test_commit.py` faqat shu papkada qolgan).

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P12b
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

Docker kerak bo'lgan qismlar (API, PostgreSQL, replika, payments, Redis) uchun avval loyiha ildizidagi konteynerlarni to'xtating, chunki portlar bir xil. Bu versiyada PostgreSQL kompyuterning `5432` portini ishlatadi, shuning uchun u yerda boshqa PostgreSQL ishlayotgan bo'lsa, uni ham to'xtating:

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
P12c 2PC o'rniga saga va outbox'ni qo'yadi.
