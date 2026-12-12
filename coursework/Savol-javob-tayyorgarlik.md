# Savol-javobga tayyorgarlik: mehmonxona bron qilish loyihasi

Bu qo'llanma ikki qismdan iborat:

1. **P01 dan P12c gacha nima qildik**: har bir dars bo'yicha nima qurildi, nima isbotlandi va o'qituvchi nima so'rashi mumkin.
2. **Mavzular sodda tilda**: kernel, tranzaksiyalar, ACID, izolyatsiya darajalari, MVCC, bloklash, exclusion constraint, navbatlar va parallel ishlash modellari. Har biri shu loyihadagi misol bilan.

Oxirida eng muhim raqamlar va qisqa javoblar jadvali bor.

---

## Loyiha bir daqiqada

**Nima bu?** Mehmonxonada xona bron qilish ilovasi. Python + FastAPI, ma'lumotlar PostgreSQL'da, kesh Redis'da. Hammasi Docker Compose bilan ishga tushadi.

**Asosiy qoida (R3):** bitta xona bitta kechaga ikki marta tasdiqlangan (Confirmed) bron qilinmaydi.

**Asosiy hikoya:** P03 da oddiy dastur yozdik va unda **ikki marta bron qilish xatosi** (race condition) borligini ko'rsatdik. Keyingi darslarda loyihani bosqichma-bosqich "haqiqiy" tizimga aylantirdik: modullar, API, kesh, xatoni ma'lumotlar bazasida tuzatish, navbat, qayta urinish, replika, ikki baza, saga.

**Asosiy belgilar** (har darsda shu misollar ishlatiladi):
- Xonalar: **R7** va **R8**.
- Mehmonlar: **Maya**, **Omar**, **Nora**, **Ali**.
- Sanalar: **12–14 noyabr** (Maya R7 ni oladi, bron raqami R101).

**Talablar (R1–R6):**
| | Talab | Misol |
|---|---|---|
| R1 | Bo'sh xonalarni qidirish | 12–14 noyabr → R7, R8 |
| R2 | Bron qilish | Maya R7 ni oladi → Accepted R101 |
| R3 | Bir kecha ikki marta bron qilinmaydi; chiqish sanasi kirishdan keyin | Omar 13–15 → Unavailable; 15–15 → InvalidDates |
| R4 | Bekor qilish | Maya R101 ni bekor qiladi → R7 yana bo'sh |
| R5 | Bronni raqami bo'yicha ko'rish | R101 → Maya, R7, 12–14, Confirmed |
| R6 | Xabar (email) yuborilmasa ham bron saqlanib qoladi | Accepted R101, `notification_failed=True` |

---

# 1-qism. P01 dan P12c gacha

## P01. Loyiha asosi (baseline)

**Nima qildik:** loyihaning "qog'oz" qismini yozdik: kim uchun, nima kerak, nima kirmaydi.
- `coursework/P01-project-baseline/`: Scope (chegara), Requirements (talablar), Glossary (atamalar lug'ati), Context, Team, Diagnostic va birinchi qaror (Decision-001: bitta ilova, uchta modul).
- Brifdagi misol konsert chiptalari ilovasi edi. Biz uni mehmonxona loyihasiga moslashtirdik (README'da moslik jadvali bor).

**Asosiy g'oya:** kod yozishdan oldin **kim**, **nima qiladi** va **qanday natija kerak**ligini aniq yozish. Har bir talabda tekshiriladigan misol bo'lishi kerak ("Maya R7 ni oladi → R101").

**Ehtimoliy savol:** *Nega talabga misol yozamiz?*
Javob: misol talabni tekshiriladigan qiladi. "Ikki marta bron qilinmasin" degan gapni test qilib bo'lmaydi, "Omar 13–15 so'rasa → Unavailable" esa test bo'ladi.

## P02. Jarayon (process) laboratoriyasi

**Nima qildik:** `parent.py` bola jarayonni (`child.py`) ishga tushirdi, uni jonli kuzatdik va natijani faylga yozdirdik (`coursework/P02-process-lab/`).
- Ko'rganimiz: bola jarayonning PID'i 2315, holati **S** (sleeping, kutmoqda), 1 ta thread, xotirasi taxminan 14,5 MB.
- 8-qadamda bolani o'zgartirdik: `EXIT_CODE = 0`, `CPU_SECONDS = 1.50`.

**Asosiy atamalar:**
- **Process (jarayon):** ishlayotgan dastur. Uning o'z xotirasi, PID raqami va kamida bitta thread'i bor.
- **PID / PPID:** jarayon raqami / uni ishga tushirgan ota jarayon raqami.
- **fork → exec → wait:** Unix'da yangi jarayon shunday yaratiladi. `fork` jarayonning nusxasini yaratadi, `exec` nusxaning ichiga boshqa dasturni yuklaydi, `wait` esa ota bolaning tugashini kutadi va chiqish kodini oladi.
- **Zombie:** tugagan, lekin otasi hali `wait` qilmagan bola. Ota `wait` qilganda u "yig'ib olinadi" (reaping).
- **User mode / kernel mode:** oddiy hisob-kitob user mode'da bajariladi. Faylga yozish yoki jarayon yaratish uchun dastur **system call** orqali kernel'dan so'raydi (batafsil 2-qismda).

## P03. Dizayn va birinchi kod

**Nima qildik:**
- UML diagrammalar chizdik: use case, class, sequence, activity (`docs/diagrams.drawio`).
- Birinchi dasturni yozdik (`hotel_booking.py`, commit `e4ebf4c`).
- Demo 9 qator chiqaradi: qidirish, bron qilish, rad etish, bekor qilish.

**Metodlar qayerda yashaydi:**
- `DateRange.overlaps`: ikki sana oralig'i ustma-ust tushadimi?
- `Reservation.blocks`: bu bron yangi bronni to'sadimi? Faqat Confirmed bron to'sadi.
- `ReservationStore.has_overlap`: barcha bronlarni faqat ombor (store) ko'radi, shuning uchun bu savolga u javob beradi.
- `BookingService`: jarayonni boshqaradi (`find_free_rooms`, `reserve`, `cancel`).

**Yarim ochiq oraliq** (`[check_in, check_out)`): chiqish kuni tun hisoblanmaydi. Maya 12–14 da turadi, demak uning tunlari 12 va 13. Nora 14–16 ni ola oladi, chunki ular bitta ham tunni bo'lishmaydi.

**Poyga xatosi (race condition):** Maya va Omar bir vaqtda R7 ni 12–14 ga bron qilishsa, **ikkalasi ham** Accepted oladi va R7 da 2 ta Confirmed bron paydo bo'ladi.
- Sababi: "tekshir, keyin bajar" (check-then-act). Ikkalasi ham `has_overlap()` ni chaqiradi (javob: bo'sh), keyin ikkalasi ham `save()` qiladi. Tekshirish va saqlash orasida boshqa so'rov "sig'ib ketadi".
- Bu xato P09 da tuzatildi.

**Ehtimoliy savol:** *Nega kod yozishdan oldin dizayn qilamiz?*
Javob: qoidalar bir joyda bo'lishi uchun. Masalan, sanalar ustma-ust tushish qoidasi faqat `DateRange.overlaps` da yashaydi, sayt va qabulxona uni qayta yozmaydi.

## P04. Refaktoring va SOLID

**Nima qildik:** kodni modullarga ajratdik, `Protocol` (interfeys) lar ajratib oldik va 8 ta unit test qo'shdik (commit `dd6db3f`).
- **Refaktoring:** kodning tuzilishini o'zgartirish, xatti-harakatini emas. Demo o'sha 9 qatorni chiqaradi, poyga xatosi esa hali ham bor (refaktoring xato tuzatmaydi).
- **Buzilgan tamoyillar:**
  - **DIP** (Dependency Inversion): `BookingService` aniq klasslarga (`ReservationStore`, `EmailSender`) bog'liq edi. Endi u abstraksiyaga (`Protocol`) bog'liq.
  - **OCP** (Open/Closed): SMS qo'shish uchun `BookingService` ni o'zgartirish kerak edi. Endi yangi `SmsNotificationSender` qo'shiladi, servisga tegilmaydi.
- **R6** paydo bo'ldi: email ketmasa ham bron saqlanadi.

**Ehtimoliy savol:** *Refaktoringdan keyin hech narsa buzilmaganini qanday bildingiz?*
Javob: 8 ta test o'tdi, demo o'sha 9 qatorni berdi, poyga demosi o'sha natijani berdi.

## P05. Sifat talablari va domen chegaralari

**Nima qildik:**
- **Sifat ssenariylari** (`docs/quality-scenarios.md`):
  - S1, tezlik: 200 mehmon qidiradi → p95 ≤ 1 soniya.
  - S2, ma'lumotlar yaxlitligi: bir vaqtda bron qilayotgan 100 juft mehmon → hech qachon ikki marta bron yo'q.
  - S3, mavjudlik: email provayderi javob bermasa ham bron saqlanadi.
- **Bounded context'lar** (`docs/contexts.md`): Rooms, Reservations, Payments, Notifications. Bir xil so'z turli kontekstda turli ma'noga ega bo'lishi mumkin.
- **Context map:** kontekstlar bir-biriga qanday bog'langani.
- **Sig'im hisobi** (`docs/capacity.md`): eng yuqori yuklama sekundiga taxminan 3,3 qidiruv (minutiga 200), bu esa sekundiga 133 ta DB so'rovi; saqlash yiliga taxminan 4,4 MB.

**Sifat ssenariysining 6 qismi:** Source (manba), Stimulus (hodisa), Environment (sharoit), Artifact (tizimning qaysi qismi), Response (javob), Measure (o'lchov).

## P06. Modulli monolit

**Nima qildik:** bitta ilova, ichida 4 ta modul (commit `0b8142e`, ADR-001).
- Har bir modulda **public** shartnoma (contract) va **internal** kod bor.
- Faqat `main.py` `.internal` ni import qila oladi.
- Chegaralarni `import-linter` va `test_architecture.py` tekshiradi (3 ta qoida):
  1. Reservations boshqa modullarning faqat public qismidan foydalanadi.
  2. Rooms hech qaysi modulga bog'liq emas.
  3. Payments va Notifications Reservations'ga bog'liq emas.
- **Ataylab buzish:** `booking.py` ga `notifications.internal` importini qo'shdik → test darhol yiqildi. Keyin qaytarib oldik.
- Natija: 11 ta tekshiruv (8 test + 3 arxitektura qoidasi).

**Ehtimoliy savol:** *Nega mikroservis emas?*
Javob: bitta jamoa, kichik yuklama (sekundiga ~3 qidiruv). Modulli monolit chegaralarni beradi, lekin tarmoq, bir nechta deploy va taqsimlangan tranzaksiya muammolarini keltirmaydi. Chegaralar kerak bo'lsa, keyin modulni servisga ajratish mumkin.

## P07. HTTP API va PostgreSQL

**Nima qildik:**
- 3 ta endpoint: `GET /rooms/availability`, `POST /reservations`, `DELETE /reservations/{id}`.
- `docs/openapi.yaml`: API shartnomasi (contract). Hozir versiyasi 1.6.0.
- Xatolar **RFC 9457 Problem Details** formatida: `Unavailable` (409), `InvalidDates`, `UnknownRoom`, `InvalidRequest`, `NotFound`.
- Qidiruvda cursor pagination (`limit`, `after`, `next`).
- Ma'lumotlar endi PostgreSQL 18 da saqlanadi (Docker Compose).
- Natija: 15 ta tekshiruv.

## P08. Redis kesh (cache-aside)

**Nima qildik:** bo'sh xonalarni qidirishni Redis'da keshlashtirdik (ADR-002).
- **Cache-aside:** avval Redis'dan so'raymiz. Bo'lmasa (miss), PostgreSQL'dan o'qiymiz va nusxasini Redis'ga yozamiz.
- Kalit: `availability:v{versiya}:{kirish}:{chiqish}`, TTL 30 soniya.
- **Invalidatsiya:** har bir muvaffaqiyatli bron yoki bekor qilish `availability:version` ni oshiradi. Shunda eski kalitlar boshqa o'qilmaydi.
- **Eskirgan natija:** invalidatsiyadan oldin R7 bron qilingandan keyin ham 30 soniya davomida qidiruv R7 ni bo'sh deb ko'rsatgan.
- **Muhim:** bron qilish hech qachon keshni o'qimaydi. Haqiqat manbai PostgreSQL.

**O'lchovlar** (1000 ta qidiruv, `tools/measure.py`):
| | O'rtacha | p95 | DB so'rovlari |
|---|---|---|---|
| Keshsiz | 5,9 ms | 13,1 ms | 2000 |
| Kesh bilan | 1,3 ms | 2,1 ms | 2 |

**Ehtimoliy savol:** *Kesh eskirgan ma'lumot bersa nima bo'ladi?*
Javob: mehmon qidiruvda bo'sh xonani ko'radi. Lekin bron qilganda PostgreSQL tekshiradi va 409 Unavailable qaytaradi, shuning uchun ikki marta bron baribir bo'lmaydi. Versiya bilan invalidatsiya buni deyarli butunlay yo'qotadi.

## P09. Poyga xatosini tuzatish

**Nima qildik:** `tools/race_http.py` ikkita bir vaqtdagi so'rov yubordi va ikki marta bronni HTTP orqali takrorladi. Keyin uni ma'lumotlar bazasida tuzatdik (ADR-003).
- `docs/interleaving.md`: 8 qadamli jadval. Ikkala tranzaksiya `SELECT count(*)` → 0 ni oladi, keyin ikkalasi ham `INSERT` qiladi.
- **Anomaliya nomi: write skew.** Ikkalasi ham bir xil to'plamni o'qiydi (bo'sh), keyin har biri **boshqa qator** qo'shadi.
- **Nega `FOR UPDATE` yordam bermaydi:** hali mavjud bo'lmagan qatorni bloklab bo'lmaydi.
- 4 ta yechim solishtirildi:
  - in-process lock: bitta jarayonda ishlaydi, ikkitasida yo'q;
  - guard row'da `FOR UPDATE`;
  - optimistic versiya;
  - exclusion constraint.
- **Tanlov: exclusion constraint** `reservations_no_overlap`. Oldidagi tekshiruv ham qoldirildi (chiroyli 409 uchun).
- Natija: endi `--race` 1 ta bron chiqaradi. 2026-12-11 da jonli tekshirdik: bir mehmon 201, ikkinchisi 409, yutqazgandan pul olinmadi.

## P10. Asinxron xabarlar va chegaralangan navbat

**Muammo:** email 1 soniya oladi va bron so'rovi uni kutib turadi (30 bron ≈ 30 soniya).

**Nima qildik** (ADR-004):
- `QueuedNotificationSender`: **chegaralangan navbat** (sig'imi 10) + 1 ta worker.
- Navbat to'lsa, `put_nowait` darhol rad etadi va hisoblaydi (`notificationsRejected`). Bron esa baribir muvaffaqiyatli bo'ladi.
- `GET /stats` da hisoblagichlar bor: accepted, rejected, completed, queued.
- Yopilishda: `close(drain=True)`: navbatdagi hamma xat yuborilguncha kutadi.
- **Cheklanmagan navbat** nega yomon: 30 000 bronda xotira cheksiz o'sadi va jarayon qulaydi.
- **Hali ham yo'qotadigan narsa:** navbat xotirada turadi. `kill -9` bo'lsa, navbatdagi xatlar yo'qoladi. Buni P12c da outbox tuzatdi.
- Rad etilgan modellar: navbatsiz, cheklanmagan navbat, actor, reactive pipeline, fork–join, structured concurrency, STM (2-qismda tushuntirilgan).

## P11. Idempotentlik va qayta urinish

**Muammo:** Maya bron qildi, lekin javob tarmoqda yo'qoldi. U qayta yuboradi va **o'z xonasi uchun** 409 oladi (chunki birinchi so'rov allaqachon bron qilgan edi).

**Nima qildik** (ADR-005):
- `Idempotency-Key` sarlavhasi. Kalit `idempotency_keys` jadvalida bron bilan **bitta tranzaksiyada** saqlanadi.
- Xuddi shu kalit va xuddi shu body → o'sha bron qaytariladi (201, o'sha R raqami).
- Xuddi shu kalit, lekin boshqa body → **422 IdempotencyKeyReused**.
- Kalitni bir vaqtda ikki so'rov "egallasa", unique violation bilan bittasi yutadi.
- **Qayta urinish yordamchisi** `with_backoff`:
  - eksponensial backoff: kutish har safar ikki baravar oshadi;
  - **jitter:** tasodifiy kutish, hamma bir vaqtda qayta urinmasligi uchun;
  - **deadline:** mijoz kutishni to'xtatadigan vaqtdan oshmaslik.

**Ehtimoliy savol:** *Nega oldin "bunday bron bormi?" deb tekshirmaymiz?*
Javob: bu yana check-then-act va unda poyga bo'ladi. Kalit esa bazada unique bo'lgani uchun atomik ishlaydi.

## P12 (P12a). Read replica va read-your-writes

**Nima qildik** (ADR-006):
- PostgreSQL replikasi (port 5433). O'qishlar replikadan, yozishlar primary'dan.
- `GET /reservations/{id}` qo'shildi.
- **Muammo:** bron qilingandan keyin sahifa yangilansa, 404 chiqardi. Replika hali o'sha yozuvni qo'llamagan edi (**replication lag**).
- **Yechim, read-your-writes:** yozgan mijozga `hotel-wrote-at` cookie beriladi. 5 soniya davomida uning o'qishlari primary'ga boradi, boshqalar replikadan o'qiydi. Javobda `Hotel-Read-From: primary|replica` sarlavhasi bor.
- **O'lchovlar** (`docs/replica-lag.md`): tinch holatda 2 ms. 200 000 qatordan keyin replika 32 MB orqada qoldi va taxminan 100 ms da yetib oldi. Ishonchli raqam `bytes_behind` (`pg_wal_lsn_diff`), chunki `replay_lag` oxirgi tasdiqlangan o'zgarishni ko'rsatadi.
- **Tajribalar:**
  - Asinxron rejimda replika to'xtasa, ilova ishlayveradi (primary'dan o'qiydi).
  - `synchronous_commit = remote_apply` bo'lsa, replika to'xtaganda COMMIT osilib qoladi.
- Natija: 30 ta tekshiruv.

## P12b. Ikki bosqichli commit (two-phase commit, 2PC)

**Muammo:** bron (hotel bazasi) va depozit (payments bazasi) ikkala bazada **yoki ikkalasida ham, yoki hech birida** saqlanishi kerak.

**Nima qildik** (ADR-007, commit `4b75ac0`):
- Uchinchi PostgreSQL: `payments`. Depozit kechasiga 120 EUR. Pul yetmasa → 402 DepositDeclined.
- **2PC:**
  1. Ikkala bazada `PREPARE TRANSACTION` ("va'da beraman").
  2. Koordinator qarorni `decisions` jadvaliga yozadi.
  3. Ikkala bazada `COMMIT PREPARED`.
- **Narxi** (`docs/two-phase-cost.md`): ketma-ket commit 0,8 ms, 2PC esa 1,4 ms (diskka 5 marta yozish, 2 emas).
- **Bloklash oynasi:** koordinator bosqichlar orasida o'lsa, tayyorlangan (prepared) tranzaksiyalar qulflarni ushlab qoladi. Boshqa so'rovlar kutadi, toki kimdir `decisions` ga qarab qo'lda tugatguncha.
- 34 ta tekshiruv, kontrakt 1.5.0.

## P12c. Outbox, saga va version vector'lar

Karta kompaniyasi bizga `PREPARE TRANSACTION` ni bermaydi, shuning uchun 2PC olib tashlandi (ADR-008, ADR-007 "Superseded").

**1. Transactional outbox:**
- **Muammo:** P10 ilovasi `kill -9` bo'lsa, bron saqlangan, lekin email abadiy yo'qolgan.
- **Yechim:** bronni tasdiqlaydigan **o'sha tranzaksiyada** `outbox` jadvaliga "BookingConfirmed" yozuvi qo'shiladi.
- Relay (`FOR UPDATE SKIP LOCKED`) uni Redis Stream broker'ga yuboradi, keyin "sent" deb belgilaydi.
- Email xizmati `emails(note_id PRIMARY KEY)` bilan idempotent.
- Natija: kamida bir marta yetkaziladi (at-least-once), email esa aniq bir marta yuboriladi.

**2. Booking saga:** bron uchta mahalliy commit'dan iborat:
1. **Pending** hold: xona band qilinadi, exclusion constraint Pending'ni ham hisoblaydi.
2. Karta kompaniyasidan `charge` (idempotent, `c-R<n>`).
3. **Confirm** yoki **release** + `refund` (`r-R<n>`): bu kompensatsiya.

Holat `saga_runs` jadvalida saqlanadi. Ilova o'lsa, ishga tushganda `resume_unfinished()` tugatadi.

Refund imkonsiz bo'lsa (karta yopiq), run **stuck** bo'ladi va "in-tray" ro'yxatiga tushadi. Odam pulni boshqa yo'l bilan qaytaradi.

Natijalar: Booked, DepositDeclined (402), RoomWithdrawn, DepositUnconfirmed.

**3. Version vector'lar** (`PUT /reservations/{id}/special-request`):
- Maya "late checkout" yozadi → 200, versiya `{"A":1}`.
- Eski versiya bilan yuborilgan tahrir → **409 VersionStale** (qayta o'qib, qayta urin).
- Boshqa mashinadan parallel tahrir `{"B":1}` → **409 EditClash**, `clashes` jadvalida saqlanadi.
- **Nega vaqt belgisi (timestamp) emas:** "last write wins" parallel tahrirni jimgina o'chirib yuboradi, soatlar esa farq qilishi mumkin.

**Bir qatorli xulosa:** agar mehmonxona pulni o'zi saqlasa, bron va depozit **bitta bazada, bitta ACID tranzaksiyada** bo'lardi. Unda na 2PC, na saga kerak bo'lardi.

Natija: kontrakt 1.6.0. Tekshiruvlar: 49 test + 3 kontrakt (brif 45 + 3 ni kutadi).

---

# 2-qism. Mavzular sodda tilda

> Eslatma: siz bergan sahifalar (teaching.ultimerinc.com) Google orqali kirishni talab qiladi, men ularni ocha olmadim. Quyidagilar mavzularning standart mazmuni, loyihadagi misollar bilan bog'langan. O'qituvchining aniq so'zlari uchun sahifalarni o'zingiz ko'rib chiqing.

## 1. Kernel turli operatsion tizimlarda

**Kernel nima?** Operatsion tizimning yadrosi: kompyuterning "boshlig'i". U boshqaradi:
- **jarayonlar:** qaysi dastur qachon CPU'da ishlaydi (scheduler);
- **xotira:** har bir jarayonga o'z xotirasi, ular bir-birinikini ko'rmaydi;
- **fayllar va disk;**
- **qurilmalar:** drayverlar orqali;
- **tarmoq.**

**User mode va kernel mode:** CPU ikki rejimda ishlaydi.
- Oddiy dastur **user mode**'da ishlaydi. U uskunaga to'g'ridan-to'g'ri tega olmaydi.
- Faylga yozish yoki yangi jarayon kerak bo'lsa, dastur **system call** qiladi (masalan `write`, `fork`). CPU kernel mode'ga o'tadi, kernel ishni bajaradi va natijani qaytaradi.
- Bu himoya: bitta dasturning xatosi butun tizimni qulatmaydi.
- P02 da shuni ko'rdik: bola jarayon hisob-kitobni user mode'da qildi, faylni esa system call orqali yozdi.

**Turli OT'larda:**
| OT | Kernel | Xususiyati |
|---|---|---|
| Linux | **Monolitik** | Deyarli hamma narsa (drayverlar, fayl tizimi) bitta katta kernel ichida. Tez, lekin drayverdagi xato butun tizimni qulatishi mumkin. Modullar yuklanishi mumkin. |
| Windows | **Hibrid** (NT kernel) | Monolitga yaqin, lekin qatlamlarga ajratilgan. Jarayon `CreateProcess` bilan bitta qadamda yaratiladi (fork yo'q). |
| macOS | **Hibrid** (XNU = Mach + BSD) | Mach mikrokernel g'oyalari + BSD qismi. Unix'ga o'xshaydi: `fork`, `exec`, `wait` bor (P02 shu yerda ishladi). |
| Mikrokernel (masalan, MINIX, QNX) | **Kichik** | Kernelda faqat eng zarur narsalar. Drayverlar user mode'da, alohida jarayon sifatida ishlaydi. Ishonchliroq, lekin xabar almashish sekinroq. |

**Savol:** *Nega Windows'da fork yo'q?*
Javob: Windows boshqacha loyihalangan: yangi jarayon darhol kerakli dastur bilan yaratiladi (`CreateProcess`). Unix'da esa avval nusxa (`fork`), keyin almashtirish (`exec`).

## 2. Tranzaksiya, commit, rollback va WAL

**Tranzaksiya:** bir nechta amalni bitta "paket" qilish. Yoki hammasi bajariladi, yoki hech biri.
- `BEGIN`: paket boshlanadi.
- `COMMIT`: hammasini doimiy saqla.
- `ROLLBACK`: hammasini bekor qil, go'yo hech narsa bo'lmagandek.

**Misol:** bron + idempotency kaliti + outbox yozuvi bitta tranzaksiyada. Agar outbox yozuvi muvaffaqiyatsiz bo'lsa, bron ham saqlanmaydi. Yarim saqlangan holat bo'lmaydi.

**WAL (Write-Ahead Log):** "avval jurnalga, keyin jadvalga".
- PostgreSQL har bir o'zgarishni avval ketma-ket jurnal fayliga yozadi va uni diskka majburan saqlaydi (`fsync`). Shundan keyingina "COMMIT bo'ldi" deydi.
- Jadval sahifalari diskka keyinroq yoziladi.
- Elektr o'chsa, qayta ishga tushganda PostgreSQL WAL'ni qayta o'qiydi (**replay**). Commit qilingan narsa tiklanadi, commit qilinmagan narsa tashlab yuboriladi.
- Ketma-ket yozish tasodifiy yozishdan tezroq, shuning uchun bu ham tez, ham ishonchli.
- **Loyihada:** replika aynan WAL'ni oqim sifatida oladi (P12). `bytes_behind` = primary va replika WAL pozitsiyalari orasidagi farq. P12b da 2PC 5 marta durable yozuv qilgani uchun sekinroq edi.

## 3. ACID

| Harf | Ma'nosi | Sodda tilda | Loyihada |
|---|---|---|---|
| **A**tomicity | Bo'linmaslik | Hammasi yoki hech narsa | Bron + outbox birga saqlanadi yoki birga bekor bo'ladi |
| **C**onsistency | Izchillik | Baza qoidalari (constraint) hech qachon buzilmaydi | `reservations_no_overlap`, `CHECK (amount >= 0)` |
| **I**solation | Ajratilganlik | Parallel tranzaksiyalar bir-biriga xalaqit bermasligi kerak (qanchalik, darajaga bog'liq) | P09 dagi write skew aynan izolyatsiya muammosi edi |
| **D**urability | Mustahkamlik | Commit bo'ldimi, elektr o'chsa ham qoladi | WAL + fsync |

**Muhim:** ACID faqat **bitta baza** ichida ishlaydi. Ikki baza (P12b) yoki tashqi karta kompaniyasi (P12c) bo'lsa, ACID yo'q. Shuning uchun 2PC yoki saga kerak bo'ldi.

## 4. Izolyatsiya darajalari va anomaliyalar

Ikkita tranzaksiya bir vaqtda ishlasa, bir-birining nimasini ko'radi?

**Anomaliyalar (nima noto'g'ri ketishi mumkin):**
- **Dirty read:** boshqa tranzaksiyaning hali commit qilinmagan o'zgarishini o'qish.
- **Non-repeatable read:** bitta qatorni ikki marta o'qiysiz va har safar boshqa qiymat olasiz (orada kimdir o'zgartirdi).
- **Phantom read:** bir xil so'rovni ikki marta bajarasiz va yangi qatorlar paydo bo'ladi.
- **Lost update:** ikkalasi o'qiydi, ikkalasi yozadi va biri ikkinchisining yozganini o'chirib yuboradi.
- **Write skew:** ikkalasi bir xil narsani o'qiydi ("bo'sh"), keyin har biri **boshqa** qator yozadi. Birgalikda qoida buziladi. **P09 dagi xato aynan shu.**

**Darajalar (PostgreSQL'da):**
| Daraja | Nimani to'xtatadi | Izoh |
|---|---|---|
| Read Uncommitted | PostgreSQL'da Read Committed kabi ishlaydi | |
| **Read Committed** (standart) | Dirty read | Har bir **so'rov** yangi snapshot ko'radi |
| Repeatable Read | + non-repeatable read, phantom | Butun **tranzaksiya** bitta snapshot ko'radi. Write skew'ni **to'xtatmaydi** |
| **Serializable** | + write skew | Natija xuddi ketma-ket bajarilgandek. Xavfli holatda bitta tranzaksiyani xato bilan to'xtatadi (`40001 serialization_failure`), ilova esa **qayta urinishi** kerak |

**Savol:** *P09 da nega Serializable'ni tanlamadingiz?*
Javob: u ham ishlaydi, lekin har bir tranzaksiyaga qayta urinish kodini qo'shish kerak bo'ladi. Exclusion constraint esa qoidani bitta joyda, bazaning o'zida, oddiy Read Committed darajasida ushlaydi (ADR-003).

## 5. MVCC, snapshot'lar va serializable retry

**MVCC (Multi-Version Concurrency Control):** PostgreSQL qatorni joyida o'zgartirmaydi, balki **yangi versiyasini** yaratadi.
- Har bir versiyada "qaysi tranzaksiya yaratdi" (`xmin`) va "qaysi o'chirdi" (`xmax`) degan belgilar bor.
- **Snapshot:** "hozir qaysi tranzaksiyalar commit bo'lgan" degan surat. Tranzaksiya faqat o'z snapshot'iga ko'rinadigan versiyalarni ko'radi.
- **Asosiy foyda:** o'quvchi yozuvchini bloklamaydi, yozuvchi ham o'quvchini bloklamaydi. Qidiruvlar bronlarni kutib turmaydi.
- Eski versiyalarni keyin **VACUUM** tozalaydi.
- **P09 jadvalida:** Maya R101 ni qo'shdi, lekin commit qilmagan. Omarning snapshot'i uni ko'rmaydi ("uncommitted and invisible"). Shuning uchun ikkalasi ham "0 ta bron" deb o'qidi.

**Serializable retry:** Serializable darajada PostgreSQL (SSI) kim nimani o'qib, nima yozganini kuzatadi.
- Ikki tranzaksiya "xavfli aylana" hosil qilsa, bittasi `40001` xato bilan bekor qilinadi.
- To'g'ri ilova shunday qiladi: xatoni ushlaydi, **butun tranzaksiyani boshidan** qayta bajaradi (backoff bilan) va bir necha urinishdan keyin to'xtaydi.
- Qayta urinishda o'qish ham yangidan bo'lishi kerak, chunki yangi snapshot endi yutgan tranzaksiyani ko'radi va "band" deb javob beradi.

## 6. Pessimistic locking (pessimistik bloklash)

**G'oya:** "To'qnashuv bo'ladi deb hisoblayman, shuning uchun oldindan qulflayman."
- `SELECT ... FOR UPDATE`: o'qilgan qatorlarni qulflaydi. Boshqa tranzaksiya ularni o'zgartirmoqchi yoki `FOR UPDATE` qilmoqchi bo'lsa, birinchisi commit/rollback qilguncha **kutadi**.
- **Muammo (P09):** bo'sh xonada qulflanadigan bron qatori **yo'q**, mavjud bo'lmagan narsani qulflab bo'lmaydi.
- **Yechim: guard row.** Har bir xona uchun bitta qator (`rooms` dagi R7) qulflanadi. Shunda R7 uchun barcha bronlar navbatga turadi.
- **Narxi:** yutqazgan so'rov kutadi. Bitta xona uchun bronlar ketma-ket bo'lib qoladi.
- **Deadlock:** A tranzaksiyasi X ni ushlab Y ni kutadi, B esa Y ni ushlab X ni kutadi. PostgreSQL buni topadi va bittasini bekor qiladi (`40P01`; loyihada `DEADLOCK_DETECTED` kodi bor).
- **Variantlar:** `NOWAIT` (kutma, darhol xato) va `SKIP LOCKED` (qulflanganini o'tkazib yubor). P12c outbox relay'i `SKIP LOCKED` ishlatadi, shunda ikki relay bitta xatni olmaydi.

## 7. Optimistic locking (optimistik bloklash)

**G'oya:** "To'qnashuv kam bo'ladi. Qulflamayman, faqat saqlash paytida tekshiraman."
- Jadvalda `version` ustuni bo'ladi. O'qiganda versiyani eslab qolasiz (masalan 5).
- Saqlaganda: `UPDATE ... SET ..., version = 6 WHERE id = ... AND version = 5`.
- 1 qator o'zgardi → muvaffaqiyat. 0 qator → kimdir sizdan oldin o'zgartirgan: **to'qnashuv**, qayta o'qib, qayta urinish kerak.
- **Foydasi:** hech kim kutmaydi, qulf yo'q.
- **Narxi:** yutqazgan rollback qiladi va qayta urinadi. To'qnashuv ko'p bo'lsa (masalan Yangi yil sanalari), ko'p ish bekorga ketadi.
- **Loyihada:**
  - P09 jadvalida "Optimistic version checking" yechim sifatida ko'rib chiqilgan.
  - P12c dagi `409 VersionStale` shu g'oyaga juda o'xshaydi: eski versiya bilan yozsangiz, rad etilasiz. Version vector'lar buni bir nechta mashina uchun kengaytiradi va "eski" bilan "parallel" ni ajratadi.
  - HTTP'da bu odatda `ETag` / `If-Match` → 412. Biz P12c da versiyani body'da yubordik, chunki clash'ni rad etish emas, saqlash kerak edi.

## 8. Exclusion constraint va "ikki marta bron yo'q" qoidasi

**Muammo:** `UNIQUE` faqat "teng" qiymatlarni taqiqlaydi. Bizga esa "**ustma-ust tushadigan**" oraliqlarni taqiqlash kerak.

**Yechim** (`db/init.sql`):
```sql
CONSTRAINT reservations_no_overlap EXCLUDE USING gist (
    room WITH =,
    daterange(check_in, check_out, '[)') WITH &&
) WHERE (status IN ('Pending', 'Confirmed'))
```
O'qilishi: "Bir xil xona (`=`) **va** ustma-ust tushadigan (`&&`) sana oralig'iga ega ikki qator bo'lishi mumkin emas, lekin faqat Pending yoki Confirmed bronlar uchun".
- `'[)'`: yarim ochiq oraliq. Chiqish kuni hisoblanmaydi, shuning uchun 12–14 va 14–16 to'qnashmaydi.
- `WHERE`: Cancelled bronlar xonani to'smaydi (R4).
- **GiST** indeksi oraliqlarni tez solishtiradi. `room WITH =` uchun `btree_gist` kengaytmasi kerak.
- **Nega bu poygani yengadi:** tekshirish va yozish endi **bitta atomik amal**. Ikki parallel `INSERT` bo'lsa, ikkinchisi birinchisining natijasini kutadi va xato oladi (`23P01`). Ilova bu xatoni `OverlapRejected` → 409 Unavailable ga aylantiradi.
- **Cheklovlari** (P09 jadvalidan): faqat bitta jadval ichida ishlaydi; ilova constraint xatosini 409 ga aylantirishi kerak; qo'shishdan oldin mavjud to'qnash qatorlarni tozalash kerak.
- **P12c:** constraint `Pending` ni ham qamrab olgani uchun ilova o'lib qolganda ham Pending hold xonani himoya qildi.

## 9. Chegaralangan navbat, backpressure va bekor qilish

**Navbat** tez ishlovchi (HTTP so'rov) va sekin ishlovchi (email) o'rtasida bufer vazifasini bajaradi.

**Cheklanmagan navbat xavfi:** kelish tezligi ketish tezligidan ko'p bo'lsa, navbat cheksiz o'sadi va xotira tugaydi. Eng yomoni, kutish vaqti ham cheksiz o'sadi.

**Chegaralangan navbat (bounded):** maksimal sig'im bor (loyihada 10). To'lganda nima qilamiz? Bu **backpressure** (teskari bosim): sekin tomon tez tomonga "sekinla" deydi.
| Strategiya | Ma'nosi | Kamchiligi |
|---|---|---|
| Block | Ishlab chiqaruvchi joy bo'shaguncha kutadi | HTTP so'rov osilib qoladi |
| **Reject** (loyihada) | Darhol rad etiladi va hisoblanadi (`put_nowait`) | Ba'zi xatlar yuborilmaydi, lekin bu ko'rinadi (`notificationsRejected`) |
| Drop oldest | Eng eskisini tashlab yuboradi | Jimgina yo'qotish |
| Timeout bilan kutish | Biroz kutadi, keyin rad etadi | Block va reject o'rtasida murosa |

**Bekor qilish va to'xtatish (cancellation / shutdown):**
- **Drain bilan:** yangi ish qabul qilinmaydi, lekin navbatdagilar tugatiladi (`queue.join()`). Loyihada Ctrl+C shunday ishlaydi.
- **Drain'siz:** navbatdagilar tashlab yuboriladi. Buni hisoblash va hisobot berish kerak.
- Cancellation'ni ishga **kooperativ** tarzda yetkazish kerak: worker "to'xta" signalini tekshiradi. Thread'ni zo'rlab o'ldirish yomon g'oya.
- **Eslatma:** chiroyli shutdown `kill -9` dan himoya qilmaydi. Shuning uchun P12c da outbox (xatni bazada saqlash) qo'shildi.

**Little qonuni:** navbatdagi o'rtacha elementlar soni = kelish tezligi × o'rtacha kutish vaqti. Email 1 soniya, kelish esa sekundiga 30 bo'lsa, 1 worker hech qachon ulgurmaydi. Shuning uchun navbat to'ladi va rad etish boshlanadi.

## 10. Parallel ishlash modellari

ADR-004 da bularning hammasi ko'rib chiqilgan va oddiy chegaralangan navbat tanlangan. Har biri qaysi muammoni hal qilishini bilish kerak.

| Model | Sodda tushuntirish | Qachon yaxshi | Nega biz tanlamadik |
|---|---|---|---|
| **Actor** | Har bir actor'ning o'z "pochta qutisi" bor, u xabarlarni **bittadan** qayta ishlaydi. Umumiy xotira yo'q, faqat xabar almashadi (Erlang, Akka). | Ko'p mustaqil holatli obyektlar, ishonchlilik (supervisor qayta ishga tushiradi) | Har bir xona uchun actor bron qilishni ham ketma-ket qilardi va qoidani bazadan ilova xotirasiga ko'chirardi. Bizga faqat email navbati kerak edi |
| **Reactive streams** | Ma'lumotlar oqimi bosqichlardan o'tadi. Iste'molchi "menga N ta ber" deydi (talab asosidagi backpressure). | Ko'p bosqichli pipeline'lar | Bizda bitta bosqich bor, oddiy navbat yetarli |
| **Fork–join** | Katta ishni bo'laklarga bo'lib parallel bajarish (fork), keyin natijalarni yig'ish (join). | CPU'ga og'ir, bo'linadigan hisob-kitob (masalan, katta massivni saralash) | Email yuborishni bo'laklarga bo'lib bo'lmaydi, u I/O'ni kutish |
| **Structured concurrency** | Bola vazifalar ota scope'dan uzoq yashamaydi. Scope tugasa, hammasi tugaydi yoki bekor bo'ladi. Xatolar yo'qolmaydi. | So'rov ichida parallel chaqiruvlar (masalan, 3 ta servisdan bir vaqtda ma'lumot olish) | Email aynan so'rovdan **uzoqroq** yashashi kerak, shuning uchun bu model maqsadga zid |
| **STM** (Software Transactional Memory) | Xotiradagi o'zgaruvchilarni tranzaksiya kabi o'zgartirish: to'qnashuv bo'lsa avtomatik qayta urinadi, qulf kerak emas (Clojure, Haskell). | Ko'p thread'lar bir nechta umumiy o'zgaruvchini birga o'zgartirganda | Bizning umumiy holatimiz xotirada emas, PostgreSQL'da. Bazaning o'z tranzaksiyalari bor |

**Xulosa:** model muammoga qarab tanlanadi. Bizning muammo "sekin I/O so'rovni ushlab turmasin va xotira cheksiz o'smasin" edi, shuning uchun eng oddiy yechim, chegaralangan navbat + worker, tanlandi.

---

# 3-qism. Tez takrorlash

## Eng muhim raqamlar
| Nima | Raqam |
|---|---|
| Demo | 9 qator, P03 dan beri bir xil |
| Testlar o'sishi | P04: 8 → P06: 11 → P07: 15 → P08: 17 → P09: 19 → P10: 22 → P11: 26 → P12: 30 → P12b: 34 → P12c: 48 (bizda 49 test + 3 kontrakt) |
| Kesh | p95 13,1 ms → 2,1 ms; 2000 → 2 so'rov |
| Replika | tinch holatda 2 ms; katta yozuvdan keyin ~100 ms; 32 MB orqada |
| 2PC narxi | 0,8 ms → 1,4 ms (+0,6 ms) |
| Depozit | kechasiga 120 EUR (2 kecha = 240) |
| Navbat | sig'imi 10, 1 worker |
| Read-your-writes | 5 soniya |
| Kesh TTL | 30 soniya |
| Kontrakt versiyasi | 1.0 → 1.6.0 |

## 8 ta ADR bir qatorda
1. **ADR-001:** modulli monolit, 4 modul, chegaralar test bilan.
2. **ADR-002:** Redis cache-aside, TTL 30 s + versiya bilan invalidatsiya, bron keshni o'qimaydi.
3. **ADR-003:** ikki marta bronga qarshi PostgreSQL exclusion constraint.
4. **ADR-004:** email uchun chegaralangan navbat + worker.
5. **ADR-005:** `Idempotency-Key`, kalit bron bilan bitta tranzaksiyada.
6. **ADR-006:** replikadan o'qish, yozgan mijoz 5 soniya primary'dan o'qiydi.
7. **ADR-007:** ikki baza uchun 2PC (keyin ADR-008 bilan almashtirildi).
8. **ADR-008:** bir bazada ACID tranzaksiya, tizim chegarasidan o'tganda outbox + saga, tahrirlar uchun version vector.

## Kutiladigan savollar va qisqa javoblar
- **Race condition nima?** Natija so'rovlarning tasodifiy tartibiga bog'liq bo'lsa. Bizda: ikki parallel bron, ikkalasi ham "bo'sh" deb o'qiydi va ikkalasi ham saqlaydi.
- **Nega ilovadagi lock yetmaydi?** Ilova 2 ta nusxada ishlasa, har birining o'z lock'i bor. Ular bir-birini ko'rmaydi.
- **Idempotent nima?** Bir marta yoki 10 marta bajarilsa ham natija bir xil. Masalan, qayta yuborilgan bron yangi bron yaratmaydi.
- **At-least-once va exactly-once farqi?** Broker xatni 2 marta yetkazishi mumkin (at-least-once). `emails` jadvalidagi primary key ikkinchisini e'tiborsiz qoldiradi, shuning uchun email bir marta ketadi ("effectively once").
- **Saga va 2PC farqi?** 2PC barcha ishtirokchilarni "va'da" bilan ushlab turadi va qulflaydi. Saga esa har bir qadamni darhol commit qiladi, xato bo'lsa **kompensatsiya** (refund, cancel) bilan orqaga qaytaradi. Saga qulf ushlamaydi, lekin oraliq holatlar ko'rinadi (Pending) va kompensatsiya ham muvaffaqiyatsiz bo'lishi mumkin (stuck).
- **Eventual consistency nima?** Replika biroz kechikadi, lekin oxir-oqibat primary bilan bir xil bo'ladi. Read-your-writes yozgan odam uchun bu kechikishni yashiradi.
- **CAP haqida so'rasa:** tarmoq uzilganda izchillik (kutish) va mavjudlik (javob berish) o'rtasida tanlash kerak. P12 dagi 2-tajriba (`remote_apply`) izchillikni tanladi va COMMIT osilib qoldi. 1-tajriba (asinxron) mavjudlikni tanladi.
