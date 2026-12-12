# Decision 001: start as one app with three modules

Optional decision note (P01 section 38).

| | |
|---|---|
| **Problem** | A small team must build version 1 of the ticket app and keep three different jobs apart: deciding a booking, saving it, and emailing the customer. |
| **Choice** | One application containing three modules: **Booking**, **Storage** and **Notification**. |
| **Alternative considered** | Three separate services, one per job. |
| **Reason** | A small team can build, run and release one application. Clear module borders still stop the email code from deciding who gets the last ticket. |
| **Benefit** | Simple to run and test. A booking and its saved record are handled in one place. |
| **Cost** | The modules are released together, so a change to the email text ships with the booking code. |
| **Reconsider when** | Another team needs to release Notification on its own schedule, or email load needs to scale apart from booking. Then compare a separate service against the extra communication, recovery and operations work it brings. |

"We chose separate services because they are modern" would be missing all of the above: the problem it solves, a benefit, a cost, and the evidence that would change the choice.

*Later evidence:* the hotel project made the same choice in `docs/adr-001-modular-monolith.md`, and enforces the module borders with `test_architecture.py`.
