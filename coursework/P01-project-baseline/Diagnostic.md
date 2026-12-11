# Diagnostic: what I already know

Personal starting point (P01 section 25). Not graded.

> **Note:** written on 2026-12-11, after P03–P12 of the hotel project, so it shows more than a first-week answer would. Replace it with your own week-one answers if the class wants the original snapshot.

| Field | My answer |
|---|---|
| Programming | I can explain `DateRange.overlaps(other)` in the hotel app. It returns whether two stays share at least one night: `self.check_in < other.check_out and other.check_in < self.check_out`. For the ticket app, the matching function would be `has_capacity(concert)`, which returns whether the concert has fewer confirmed bookings than its capacity. |
| SQL | To find Alex's saved Friday booking I would filter by customer **and** concert: `SELECT id, status FROM bookings WHERE customer_email = 'alex@example.test' AND concert_id = 'friday';` |
| Computer | Working data that was never saved disappears when the program closes or crashes, because it lived only in the process's memory. Only what was written to storage, such as a committed database row, can be found later. (Confirmed in P02.) |
| Learning goal | How do two overlapping requests avoid both taking the last ticket, if each one checked "is there space?" before either saved? |
