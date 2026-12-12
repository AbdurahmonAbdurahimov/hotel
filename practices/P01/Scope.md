# Scope: concert ticket app, version 1

Fictional classroom project. Organiser Claire takes concert requests through messages today. She needs an app that keeps an accurate list of confirmed bookings and tells each customer what happened.

The first version has 20 unnumbered tickets per concert, one ticket per customer, and no payment.

## People and their needs

Each line names a person, the action they take, and the result they need.

| Person | Action | Result they need |
|---|---|---|
| Customer Alex (and Emma) | Asks for one ticket to Friday's concert | An honest answer: **Confirmed** with a booking reference such as B42, or **Sold out**. Never a "maybe". |
| Organiser Claire | Opens Friday's confirmed-booking list | The list matches the saved bookings exactly. Never more than 20, and no one listed twice. |
| Support worker Daniel | Looks up booking B42 when Alex is unsure whether it went through | Enough information (concert, customer, status) to explain the result, without creating another booking. |

## First-version boundary

| Included in version 1 | Not included yet | Why not |
|---|---|---|
| See a concert and its stated availability | Payment | Claire has not agreed any payment rules. |
| Request one ticket and get a clear result | Cancellation | Claire's policy is unresolved (see below). |
| Reopen **My bookings** and find a saved booking | Waiting list | Claire's policy is unresolved (see below). |
| | Numbered seats | Version 1 tickets are unnumbered. |
| | More than one ticket per customer per concert | Version 1 rule. Claire to confirm whether it is permanent. |

Anything in the right-hand columns is **not** silently built into version 1.

## Unresolved policies

Claire, the organiser, owns these business decisions. We record her answers when we get them. Until then, none of these features is promised.

| # | Question | Why it matters | Owner | Status |
|---|---|---|---|---|
| U1 | If a customer cancels, who gets the freed ticket: the next person on a waiting list, or whoever asks first? | The capacity rule needs an agreed result before a cancelled ticket becomes available again. | Claire | Unresolved |
| U2 | Can a customer cancel, until when, and does capacity go back up straight away? | Decides when the count of confirmed bookings goes down. | Claire | Unresolved |
| U3 | Is "one ticket per customer" permanent, or only for version 1? | Decides whether the duplicate rule (B2 in Requirements.md) stays. | Claire | Unresolved |
| U4 | How does the app know two requests come from the same customer: email, account, or something else? | The duplicate rule needs a way to identify "the same customer". | Claire, with the team | Unresolved |
