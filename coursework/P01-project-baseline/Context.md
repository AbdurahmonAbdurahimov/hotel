# Context sketch: who talks to the ticket app

The box is the system we are planning. Everyone else is outside it. Internal modules (Booking, Storage, Notification) are left out here; see the module view below.

```text
                        booking request ──────────▶
   ┌──────────────┐                                     ┌──────────────────────┐
   │ Customer     │ ◀────────── booking result          │                      │
   │ (Alex, Emma) │                                     │                      │
   └──────────────┘                                     │                      │
                                                        │                      │      send confirmation for B42
   ┌──────────────┐  request confirmed-booking list ──▶ │                      │ ──────────────────────────────▶ ┌────────────────┐
   │ Organiser    │                                     │      Ticket app      │                                 │ Email provider │
   │ Claire       │ ◀── confirmed-booking list          │                      │ ◀────────────── sent or failed  └────────────────┘
   └──────────────┘                                     │                      │
                                                        │                      │
   ┌──────────────┐            lookup B42 ────────────▶ │                      │
   │ Support      │                                     │                      │
   │ Daniel       │ ◀──────── B42 booking status        └──────────────────────┘
   └──────────────┘
```

| From | To | Message |
|---|---|---|
| Customer | Ticket app | booking request (concert, customer) |
| Ticket app | Customer | booking result: Confirmed B42, or Sold out |
| Organiser Claire | Ticket app | request the confirmed-booking list for a concert |
| Ticket app | Organiser Claire | confirmed-booking list (saved bookings only) |
| Support Daniel | Ticket app | look up B42 |
| Ticket app | Support Daniel | B42 booking status (read only; creates nothing) |
| Ticket app | Email provider | send confirmation for B42 |
| Email provider | Ticket app | sent or failed |

Check: every arrow has a direction and a message. Every request has a reply arrow.

## Inside the box: one job per module

This is not part of the outside sketch. It shows the jobs inside the app (P01 section 36).

| Module | Its one job | What it must **not** do |
|---|---|---|
| Booking | Decide whether a request is confirmed or sold out, keeping rules B1 and B2 true | Send email |
| Storage | Remember each booking and its status | Decide who gets the last ticket |
| Notification | Try to deliver the confirmation email, and retry if it fails | Change or remove a booking. A failed email leaves B42 Confirmed. |
