# P05: Sifat ssenariylari va bounded context'lar

**Manba:** git commit `0e2b961`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
Tizim nima qilishidan tashqari, **qanchalik yaxshi** qilishi kerakligini o'lchanadigan qilib yozish va domenni mustaqil qismlarga (bounded context) ajratish.

## Nima qilindi
- `docs/quality-scenarios.md` da sifat ssenariylarini 6 qismli shaklda (Source, Stimulus, Environment, Artifact, Response, Measure) yozdik:
  - **S1, tezlik:** 200 mehmon 12–14 noyabrni qidiradi → p95 ≤ 1 soniya.
  - **S2, ma'lumotlar yaxlitligi:** 100 juft mehmon bir vaqtda bitta xonani oladi → hech qachon ikki marta bron yo'q.
  - **S3, mavjudlik:** email provayderi javob bermaydi → bron baribir saqlanadi.
- `docs/contexts.md` da to'rtta bounded context'ni ajratdik: **Rooms**, **Reservations**, **Payments**, **Notifications**. Har birining so'zlari, qoidalari va egasi bor. Bir xil so'z turli kontekstda turli ma'no berishi ham ko'rsatilgan.
- `docs/diagrams.drawio` ga context map qo'shildi: kontekstlar bir-biri bilan qanday bog'lanadi.

## Asosiy yangi yoki o'zgargan fayllar
`docs/quality-scenarios.md`, `docs/contexts.md`, `docs/diagrams.drawio`

## Natija va tekshiruvlar
- Bu dars faqat hujjatlarni o'zgartirdi, kod P04 dagidek.
- 8 ta test o'tadi, demo o'sha 9 qator, `--race` hali 2 ta bron.

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P05
python -m unittest discover -p 'test_*.py'
```

```bash
python main.py --demo
```

```bash
python main.py --race
```

## Keyingi qadam
P06 shu to'rt kontekstni kodda to'rtta modulga aylantiradi.
