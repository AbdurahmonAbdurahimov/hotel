# Amaliyotlar: P01 dan P12c gacha

Har bir papka bitta amaliyot (practice). P01 va P02 da shu darslarning yozma ishlari turibdi. P03–P12c esa mehmonxona loyihasining **shu dars oxiridagi holati**: git tarixidan olingan nusxa. Har bir papkadagi `README.md` da o'sha darsda nima qilingani, qaysi fayllar qo'shilgani va natijasi yozilgan.

**Hozirgi, ishlaydigan loyiha** repozitoriy ildizida (`../`). U P12c ustiga veb frontend, README, hujjatlardagi tuzatishlar va 2026-12-11 dagi qayta tekshiruvlarni qo'shgan.

| Amaliyot | Mavzu | Manba commit | Testlar |
|---|---|---|---|
| [P01](P01/) | Loyiha asosi: chegara, talablar, atamalar, birinchi qaror | `6e1dd56` | kod yo'q |
| [P02](P02/) | OS laboratoriyasi: jarayon, fork/exec/wait, user va kernel mode | `6e1dd56` | kod yo'q |
| [P03](P03/) | UML dizayn, birinchi dastur, ikki marta bron xatosini ko'rsatish | `e4ebf4c` | 0, `--race` = 2 bron |
| [P04](P04/) | Refaktoring, SOLID (DIP, OCP), R6, birinchi testlar | `dd6db3f` | 8 |
| [P05](P05/) | Sifat ssenariylari S1–S3, bounded context'lar, context map | `0e2b961` | 8 |
| [P06](P06/) | Modulli monolit, 4 modul, arxitektura chegaralari, ADR-001 | `0b8142e` | 11 |
| [P07](P07/) | HTTP API, OpenAPI, Problem Details, PostgreSQL | `7c86489` | 15 |
| [P08](P08/) | Redis cache-aside, `GET /stats`, o'lchov, ADR-002 | `b3b5e2f` | 17 |
| [P09](P09/) | Poyga xatosini exclusion constraint bilan tuzatish, ADR-003 | `6f019fa` | 19, `--race` = 1 bron |
| [P10](P10/) | Chegaralangan navbat, backpressure, ADR-004 | `94b806f` | 22 |
| [P11](P11/) | `Idempotency-Key`, backoff + jitter bilan qayta urinish, ADR-005 | `6d4213f` | 26 |
| [P12](P12/) | Read replica va read-your-writes (P12a), ADR-006 | `32678c1` | 30 |
| [P12b](P12b/) | Ikki bazada two-phase commit, ADR-007 | `4b75ac0` | 34 |
| [P12c](P12c/) | Outbox, booking saga, version vector'lar, ADR-008 | `b45a53a` | 48 |

Testlar soniga 3 ta arxitektura testi ham kiradi (P06 dan boshlab). Barcha sonlar 2026-12-12 da har bir papkaning o'zida qayta ishga tushirib tekshirildi. Demo hammasida bir xil 9 qatorni beradi, faqat P12c bronlarda "Booked" deb yozadi (u ildizda "Accepted" ga tuzatilgan).

**Savol-javobga tayyorgarlik:** [Savol-javob-tayyorgarlik.md](Savol-javob-tayyorgarlik.md). Unda barcha darslar va asosiy mavzular (tranzaksiya, ACID, izolyatsiya, MVCC, bloklash, navbatlar) sodda tilda tushuntirilgan.

**Nusxalar haqida:** papkalar git tarixidan olingan, shuning uchun ularni tahrirlash shart emas. Har bir dars commitini to'g'ridan-to'g'ri ham ko'rish mumkin, masalan:

```bash
git show 6f019fa --stat
```
