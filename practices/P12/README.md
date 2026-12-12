# P12: Read replica va read-your-writes (P12a)

**Manba:** git commit `32678c1`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
O'qishlarni replikaga yuborib primary'ni yengillatish, lekin yozgan odam o'z yozganini darhol ko'rishini ta'minlash.

## Nima qilindi
- `docker-compose.yml` ga PostgreSQL replikasi qo'shildi (port 5433, `db/pg_hba.conf`).
- `GET /reservations/{id}` qo'shildi (R5).
- Muammo: bron qilingandan keyin sahifa yangilansa 404 chiqqan. Replika hali o'sha yozuvni qo'llamagan edi (**replication lag**).
- `hotel_booking/api_reads.py`: **read-your-writes**.
  - Yozgan mijozga `hotel-wrote-at` cookie beriladi va 5 soniya davomida uning o'qishlari primary'ga boradi. Boshqalar replikadan o'qiydi.
  - Javobda `Hotel-Read-From: primary|replica` sarlavhasi bor.
- `docs/replica-lag.md`:
  - Uchta o'lchov: tinch holatda 2 ms; 200 000 qatordan keyin 32 MB orqada; ~100 ms da yetib oladi. `bytes_behind` nega ishonchliroq ekani ham yozilgan.
  - Ikkita tajriba: asinxron replika to'xtasa ilova ishlayveradi; `synchronous_commit = remote_apply` da esa COMMIT osilib qoladi.
- `docs/requests/*.json`: curl uchun tayyor so'rov fayllari (Maya, Omar, Nora, Ali).
- `docs/adr-006-read-replica.md`.

## Asosiy yangi yoki o'zgargan fayllar
`hotel_booking/api_reads.py`, `db/pg_hba.conf`, `docker-compose.yml`, `docs/replica-lag.md`, `docs/requests/`, `docs/adr-006-read-replica.md`

## Natija va tekshiruvlar
- 30 ta tekshiruv o'tadi (4 ta yangi replika testi) va `lint-imports` 3 kept.
- Bu papka `32678c1` commitidan olingan. U asl P12 commiti (`8aef67f`) dan keyin P10–P12 ga kiritilgan tuzatishlarni ham o'z ichiga oladi, ya'ni P12 ning yakuniy holati shu.

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P12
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

Docker kerak bo'lgan qismlar (API, PostgreSQL, replika, Redis) uchun avval loyiha ildizidagi konteynerlarni to'xtating, chunki portlar bir xil. Bu versiyada PostgreSQL kompyuterning `5432` portini ishlatadi, shuning uchun u yerda boshqa PostgreSQL ishlayotgan bo'lsa, uni ham to'xtating:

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
P12b da bron va depozit ikki xil bazada saqlanadi.
