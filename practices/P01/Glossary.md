# Glossary: five business words

One meaning per word, used the same way in Scope.md, Requirements.md and Context.md.

| Term | Meaning in this project | Where it is used |
|---|---|---|
| **Concert** | One event on one date that customers request a ticket for, such as Friday's concert. Capacity belongs to a concert, not to the whole app. | F1, F2, B1 |
| **Capacity** | The maximum number of confirmed bookings for one concert. Version 1 uses 20. | B1, sold-out requirement |
| **Confirmed booking** | A **saved** record that gives one customer entry to one concert, with a reference such as B42. It does **not** mean an email was delivered or a green banner was shown. | F2, F3, B1, B2, Q3 |
| **Sold out** | A concert's confirmed bookings have reached its capacity. The app shows "Sold out" and saves no new booking. | B1, last-ticket example |
| **Cancellation** | Releasing a confirmed booking. **The policy is unresolved:** Claire has not agreed who can cancel, when, or who gets the freed ticket (U1, U2). It is not part of version 1. | Scope: unresolved policies |

## Consistency check

- **Example:** B42 is saved for Alex and Friday, and the email has not been delivered.
- **Correct wording:** "B42 is **Confirmed**; email **pending**." The email is retried without saving a second booking.
- **Wrong wording:** "B42 is not confirmed yet because the email failed." This uses a second meaning of "Confirmed", which is not allowed.
