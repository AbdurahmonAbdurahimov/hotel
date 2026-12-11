# Requirements: concert ticket app, version 1

All examples use Friday's fictional concert: capacity 20, one ticket per customer. Words in **bold** are defined in Glossary.md.

## Three functional needs

Each need has a starting situation, a customer action, what the customer sees, and what changes in saved data.

### F1: See availability

| | |
|---|---|
| Start | Friday is listed with 19 **confirmed bookings** out of a **capacity** of 20. |
| Action | Alex selects Friday. |
| Visible result | "1 ticket left at the moment". This describes the moment only; it does not promise that a later request will succeed. |
| Saved data | No change. Viewing saves nothing. |

### F2: Book one ticket

| | |
|---|---|
| Start | Friday has 19 confirmed bookings out of 20, and Alex has no Friday booking. |
| Action | Alex clicks **Book** for Friday. |
| Visible result | "Confirmed: booking B42, Friday's concert, 1 ticket." The email status is shown separately, for example "Email pending". |
| Saved data | B42 is saved as Confirmed for Alex and Friday. Friday now has 20 confirmed bookings. |

### F3: Check a saved booking

| | |
|---|---|
| Start | B42 is saved for Alex and Friday. |
| Action | Alex opens **My bookings**. |
| Visible result | B42 is shown as Confirmed for Friday. |
| Saved data | No change. No new booking is saved, and Friday stays at 20. |

## Two booking rules

These rules must stay true after every change, including when two requests overlap or one request is repeated.

### B1: Capacity

> For each concert, the number of confirmed bookings never goes above that concert's capacity.

Sold-out requirement (checks B1):

| | |
|---|---|
| Start | Friday has 20 confirmed bookings out of 20. |
| Action | Alex clicks **Book**. |
| Visible result | "**Sold out**". |
| Saved data | No new booking is saved, and the count stays at 20. |

Last-ticket acceptance example (proposed check; not run yet):

| | |
|---|---|
| Start | Friday has 19 confirmed bookings out of 20. |
| Action | Alex and Emma click **Book** for Friday at overlapping times. |
| Passing result | Exactly one of them gets a new confirmation and the other sees Sold out. The final saved count is **20**. |
| Note | Two successful network replies would not prove this rule held. Only the saved count can show it. |

### B2: No duplicate booking

> In version 1, one customer has at most one confirmed booking per concert.

Repeat-click check (checks B2):

| | |
|---|---|
| Start | Alex already has confirmed booking B42 for Friday. |
| Action | Alex sends the same Friday booking request again, for example after a double click or a retry. |
| Visible result | B42 is returned again ("You already have booking B42"). |
| Saved data | No second Friday booking is saved for Alex, and the count does not change. |

These rules say **what** must stay true. They do not choose **how** (a database constraint, a lock, and so on). That choice comes later.

## Three quality concerns

### Q1: Accessibility

| | |
|---|---|
| Condition | Alex uses only a keyboard, no mouse. |
| Action | He moves to Friday, selects it, presses Book, and moves to the result. |
| Checkable result | He can finish every step and read the outcome (Confirmed B42 or Sold out). Focus is visible at each step. |

### Q2: Recovery after a missing reply

| | |
|---|---|
| Condition | Alex clicks Book but his connection drops before the reply arrives. |
| Action | He opens My bookings, or asks Daniel to look up his booking, before trying again. |
| Checkable result | He can see whether B42 was saved. Trying again never creates a second booking (B2). |

### Q3: Clear status, and response time

| | |
|---|---|
| Condition | B42 is saved but the confirmation email has not been delivered yet. |
| Action | Alex looks at the result screen. |
| Checkable result | The screen shows "Booking confirmed" and "Email pending" as two separate facts, so a missing email never looks like a missing booking. |

**Response time (proposed):**

- **Planned check:** send 20 synthetic booking requests in one stated test environment, and measure the time from a request arriving to the visible result.
- **Target:** *to agree with Claire.* This is not measured yet.
- Until then, we make **no** claim that the app is fast.
