"""Sends a burst of bookings as fast as it can, then reads GET /stats.

  python tools/burst.py
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

BASE = f"http://localhost:{os.getenv('HOTEL_PORT', '5080')}"
BURST = 30


def book(night: int, room: str) -> tuple[int, float]:
    body = {
        "guestName": f"Guest{night}{room}",
        "guestEmail": f"guest{night}{room}@example.com",
        "room": room,
        "checkIn": f"2026-12-{night:02d}",
        "checkOut": f"2026-12-{night + 1:02d}",
    }
    request = urllib.request.Request(
        f"{BASE}/reservations",
        method="POST",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request) as response:
            response.read()
            return response.status, time.monotonic() - started
    except urllib.error.HTTPError as error:
        error.read()
        return error.code, time.monotonic() - started


def main() -> None:
    print(f"Sending {BURST} bookings, one after another...\n")
    accepted = rejected = 0
    slowest = 0.0
    started = time.monotonic()
    for index in range(BURST):
        night, room = 1 + index // 2, "R7" if index % 2 == 0 else "R8"
        status, seconds = book(night, room)
        slowest = max(slowest, seconds)
        if status == 201:
            accepted += 1
        else:
            rejected += 1
    total = time.monotonic() - started

    print(f"Accepted: {accepted}")
    print(f"Rejected: {rejected}")
    print(f"Slowest booking: {slowest * 1000:.0f} ms" if slowest < 1 else f"Slowest booking: {slowest:.2f} s")
    print(f"Total: {total:.1f} s\n")
    with urllib.request.urlopen(f"{BASE}/stats") as response:
        print("GET /stats")
        print(response.read().decode())


if __name__ == "__main__":
    main()
