(() => {
  const DEPOSIT_PER_NIGHT = 120;
  const RECENT_STORAGE_KEY = "hotel.recentReservations";

  const state = {
    selectedRoom: null,
    checkIn: "2026-11-12",
    checkOut: "2026-11-14",
    currentReservation: null,
  };

  // Elements
  const navButtons = document.querySelectorAll(".nav-btn");
  const panels = document.querySelectorAll(".panel");

  const searchForm = document.getElementById("search-form");
  const checkInInput = document.getElementById("check-in");
  const checkOutInput = document.getElementById("check-out");
  const searchSource = document.getElementById("search-source");
  const searchFeedback = document.getElementById("search-feedback");
  const roomsList = document.getElementById("rooms-list");

  const bookingCard = document.getElementById("booking-card");
  const bookingSummary = document.getElementById("booking-summary");
  const closeBookingBtn = document.getElementById("close-booking");
  const bookingForm = document.getElementById("booking-form");
  const guestNameInput = document.getElementById("guest-name");
  const guestEmailInput = document.getElementById("guest-email");
  const idempotencyInput = document.getElementById("idempotency-key");
  const newKeyBtn = document.getElementById("new-key-btn");
  const depositAmount = document.getElementById("deposit-amount");
  const bookSubmitBtn = document.getElementById("book-submit");
  const bookingFeedback = document.getElementById("booking-feedback");

  const lookupForm = document.getElementById("lookup-form");
  const lookupIdInput = document.getElementById("lookup-id");
  const lookupFeedback = document.getElementById("lookup-feedback");
  const recentBookings = document.getElementById("recent-bookings");
  const recentList = document.getElementById("recent-list");

  const reservationCard = document.getElementById("reservation-card");
  const resIdEl = document.getElementById("res-id");
  const resStatusEl = document.getElementById("res-status");
  const resSourceEl = document.getElementById("res-source");
  const resRoomEl = document.getElementById("res-room");
  const resCheckInEl = document.getElementById("res-checkin");
  const resCheckOutEl = document.getElementById("res-checkout");
  const resVersionEl = document.getElementById("res-version");
  const refreshResBtn = document.getElementById("refresh-res");

  const specialForm = document.getElementById("special-form");
  const specialTextInput = document.getElementById("special-text");
  const specialBasedOnInput = document.getElementById("special-based-on");
  const specialSubmitBtn = document.getElementById("special-submit");
  const specialFeedback = document.getElementById("special-feedback");
  const vecCurrentBtn = document.getElementById("vec-current");
  const vecStaleBtn = document.getElementById("vec-stale");
  const vecClashBtn = document.getElementById("vec-clash");

  const cancelBtn = document.getElementById("cancel-btn");
  const cancelFeedback = document.getElementById("cancel-feedback");

  const refreshStatsBtn = document.getElementById("refresh-stats");
  const statSearches = document.getElementById("stat-searches");
  const statQueries = document.getElementById("stat-queries");
  const statHits = document.getElementById("stat-hits");
  const statMisses = document.getElementById("stat-misses");
  const statsFeedback = document.getElementById("stats-feedback");

  // Helpers
  function switchTab(name) {
    navButtons.forEach((btn) => btn.classList.toggle("is-active", btn.dataset.tab === name));
    panels.forEach((panel) => panel.classList.toggle("is-active", panel.id === `tab-${name}`));
    if (name === "pulse") {
      loadStats();
    }
  }

  function showNotice(el, kind, html) {
    el.className = `notice notice-${kind}`;
    el.innerHTML = html;
    el.hidden = false;
  }

  function hideNotice(el) {
    el.hidden = true;
    el.textContent = "";
  }

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = String(text);
    return div.innerHTML;
  }

  function nightsBetween(checkIn, checkOut) {
    const start = new Date(`${checkIn}T00:00:00Z`);
    const end = new Date(`${checkOut}T00:00:00Z`);
    const diff = Math.round((end - start) / 86400000);
    return Number.isFinite(diff) && diff > 0 ? diff : 0;
  }

  function generateKey() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return `k-${window.crypto.randomUUID().slice(0, 8)}`;
    }
    return `k-${Math.random().toString(36).slice(2, 10)}`;
  }

  function loadRecentIds() {
    try {
      const raw = localStorage.getItem(RECENT_STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed.slice(0, 6) : [];
    } catch {
      return [];
    }
  }

  function saveRecentId(id) {
    const list = [id, ...loadRecentIds().filter((item) => item !== id)].slice(0, 6);
    try {
      localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(list));
    } catch {
      // ignore storage errors
    }
    renderRecent();
  }

  function renderRecent() {
    const ids = loadRecentIds();
    recentList.innerHTML = "";
    if (!ids.length) {
      recentBookings.hidden = true;
      return;
    }
    recentBookings.hidden = false;
    ids.forEach((id) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip mono";
      btn.textContent = id;
      btn.addEventListener("click", () => {
        lookupIdInput.value = id;
        fetchReservation(id);
      });
      recentList.appendChild(btn);
    });
  }

  // Search availability
  async function searchRooms() {
    hideNotice(searchFeedback);
    state.checkIn = checkInInput.value;
    state.checkOut = checkOutInput.value;
    const nights = nightsBetween(state.checkIn, state.checkOut);

    const url = `/rooms/availability?checkIn=${encodeURIComponent(state.checkIn)}&checkOut=${encodeURIComponent(state.checkOut)}`;
    try {
      const res = await fetch(url, { credentials: "same-origin" });
      const data = await res.json();
      if (!res.ok) {
        searchSource.hidden = true;
        roomsList.innerHTML = "";
        bookingCard.hidden = true;
        showNotice(searchFeedback, "err", `<strong>${escapeHtml(data.title || "Error")}:</strong> ${escapeHtml(data.detail || "Search failed.")}`);
        return;
      }

      const readFrom = res.headers.get("Hotel-Read-From");
      searchSource.textContent = readFrom ? `source: ${readFrom}` : "source: cache";
      searchSource.hidden = false;

      renderRooms(data.rooms || [], nights);
    } catch {
      showNotice(searchFeedback, "err", "Could not reach the hotel server.");
    }
  }

  function renderRooms(rooms, nights) {
    roomsList.innerHTML = "";
    if (!rooms.length) {
      roomsList.innerHTML = `<div class="empty-state">No rooms available for ${escapeHtml(state.checkIn)} &ndash; ${escapeHtml(state.checkOut)}.</div>`;
      bookingCard.hidden = true;
      state.selectedRoom = null;
      return;
    }

    rooms.forEach((room) => {
      const card = document.createElement("div");
      card.className = "room-card" + (state.selectedRoom && state.selectedRoom.number === room.number ? " is-selected" : "");

      const total = nights * DEPOSIT_PER_NIGHT;
      card.innerHTML = `
        <div>
          <div class="room-meta">
            <span class="room-number">${escapeHtml(room.number)}</span>
            <span class="room-type">${escapeHtml(room.type)}</span>
          </div>
          <p class="room-price">${total} EUR deposit (${nights} ${nights === 1 ? "night" : "nights"})</p>
        </div>
        <button class="btn btn-ghost btn-sm" type="button">Select room</button>
      `;

      card.querySelector("button").addEventListener("click", () => selectRoom(room, nights));
      roomsList.appendChild(card);
    });
  }

  function selectRoom(room, nights) {
    state.selectedRoom = room;
    document.querySelectorAll(".room-card").forEach((el) => {
      const num = el.querySelector(".room-number")?.textContent;
      el.classList.toggle("is-selected", num === room.number);
    });

    bookingSummary.textContent = `Room ${room.number} (${room.type}) · ${state.checkIn} to ${state.checkOut} (${nights} ${nights === 1 ? "night" : "nights"})`;
    depositAmount.textContent = `${nights * DEPOSIT_PER_NIGHT} EUR`;
    if (!idempotencyInput.value.trim()) {
      idempotencyInput.value = generateKey();
    }
    hideNotice(bookingFeedback);
    bookingCard.hidden = false;
    bookingCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // Book reservation
  async function submitBooking(event) {
    event.preventDefault();
    if (!state.selectedRoom) return;

    hideNotice(bookingFeedback);
    bookSubmitBtn.disabled = true;

    const payload = {
      guestName: guestNameInput.value.trim(),
      guestEmail: guestEmailInput.value.trim(),
      room: state.selectedRoom.number,
      checkIn: state.checkIn,
      checkOut: state.checkOut,
    };

    const headers = { "Content-Type": "application/json" };
    const key = idempotencyInput.value.trim();
    if (key) {
      headers["Idempotency-Key"] = key;
    }

    try {
      const res = await fetch("/reservations", {
        method: "POST",
        credentials: "same-origin",
        headers,
        body: JSON.stringify(payload),
      });
      const data = await res.json();

      if (res.status === 201) {
        saveRecentId(data.id);
        showNotice(
          bookingFeedback,
          "ok",
          `Booked <strong class="mono">${escapeHtml(data.id)}</strong> (${escapeHtml(data.status)}). <a href="#view" id="jump-to-res">View reservation &rarr;</a>`
        );
        document.getElementById("jump-to-res")?.addEventListener("click", (e) => {
          e.preventDefault();
          lookupIdInput.value = data.id;
          switchTab("manage");
          fetchReservation(data.id);
        });
        await searchRooms();
      } else {
        const kind = res.status === 409 ? "warn" : "err";
        const retryAfter = res.headers.get("Retry-After");
        const suffix = retryAfter ? ` (Retry-After: ${escapeHtml(retryAfter)}s)` : "";
        showNotice(
          bookingFeedback,
          kind,
          `<strong>${escapeHtml(data.title || `HTTP ${res.status}`)}:</strong> ${escapeHtml(data.detail || "Booking refused.")}${suffix}`
        );
      }
    } catch {
      showNotice(bookingFeedback, "err", "Network error while creating reservation.");
    } finally {
      bookSubmitBtn.disabled = false;
    }
  }

  // Reservation lookup & management
  async function fetchReservation(id) {
    const cleanId = id.trim();
    if (!cleanId) return;

    hideNotice(lookupFeedback);
    hideNotice(specialFeedback);
    hideNotice(cancelFeedback);

    try {
      const res = await fetch(`/reservations/${encodeURIComponent(cleanId)}`, {
        credentials: "same-origin",
      });
      const data = await res.json();
      const readFrom = res.headers.get("Hotel-Read-From") || "primary";

      if (!res.ok) {
        reservationCard.hidden = true;
        state.currentReservation = null;
        showNotice(
          lookupFeedback,
          "err",
          `<strong>${escapeHtml(data.title || "Error")}</strong> (read from <span class="mono">${escapeHtml(readFrom)}</span>): ${escapeHtml(data.detail || "Not found.")}`
        );
        return;
      }

      state.currentReservation = data;
      saveRecentId(data.id);
      renderReservation(data, readFrom);
    } catch {
      showNotice(lookupFeedback, "err", "Could not fetch reservation.");
    }
  }

  function renderReservation(res, readFrom) {
    resIdEl.textContent = res.id;
    resStatusEl.textContent = res.status;
    resStatusEl.className = "pill";
    if (res.status === "Cancelled") resStatusEl.classList.add("pill-err");
    else if (res.status === "Pending") resStatusEl.classList.add("pill-warn");

    resSourceEl.textContent = `read: ${readFrom}`;
    resRoomEl.textContent = res.room;
    resCheckInEl.textContent = res.checkIn;
    resCheckOutEl.textContent = res.checkOut;
    resVersionEl.textContent = JSON.stringify(res.version || {});

    specialTextInput.value = res.specialRequest ?? "";
    specialBasedOnInput.value = JSON.stringify(res.version || {});

    const isConfirmed = res.status === "Confirmed";
    specialSubmitBtn.disabled = !isConfirmed;
    cancelBtn.disabled = !isConfirmed;

    reservationCard.hidden = false;
  }

  async function saveSpecialRequest(event) {
    event.preventDefault();
    if (!state.currentReservation) return;

    hideNotice(specialFeedback);
    let basedOn;
    try {
      basedOn = JSON.parse(specialBasedOnInput.value);
    } catch {
      showNotice(specialFeedback, "err", "basedOn must be valid JSON, e.g. {} or {\"A\":1}.");
      return;
    }

    const rawText = specialTextInput.value;
    const payload = {
      specialRequest: rawText.length === 0 ? null : rawText,
      basedOn,
    };

    specialSubmitBtn.disabled = true;
    try {
      const res = await fetch(`/reservations/${encodeURIComponent(state.currentReservation.id)}/special-request`, {
        method: "PUT",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();

      if (res.ok) {
        state.currentReservation.specialRequest = data.specialRequest;
        state.currentReservation.version = data.version;
        renderReservation(state.currentReservation, "primary");
        showNotice(
          specialFeedback,
          "ok",
          `Saved. Version advanced to <strong class="mono">${escapeHtml(JSON.stringify(data.version))}</strong>.`
        );
      } else {
        const kind = res.status === 409 ? "warn" : "err";
        showNotice(
          specialFeedback,
          kind,
          `<strong>${escapeHtml(data.title || `HTTP ${res.status}`)}:</strong> ${escapeHtml(data.detail || "Could not save edit.")}`
        );
      }
    } catch {
      showNotice(specialFeedback, "err", "Network error while saving special request.");
    } finally {
      specialSubmitBtn.disabled = state.currentReservation?.status !== "Confirmed";
    }
  }

  async function cancelReservation() {
    if (!state.currentReservation) return;
    hideNotice(cancelFeedback);
    cancelBtn.disabled = true;

    try {
      const res = await fetch(`/reservations/${encodeURIComponent(state.currentReservation.id)}`, {
        method: "DELETE",
        credentials: "same-origin",
      });

      if (res.status === 204) {
        await fetchReservation(state.currentReservation.id);
        showNotice(cancelFeedback, "ok", "Reservation cancelled. The room is free again.");
        await searchRooms();
      } else {
        const data = await res.json();
        showNotice(
          cancelFeedback,
          "err",
          `<strong>${escapeHtml(data.title || `HTTP ${res.status}`)}:</strong> ${escapeHtml(data.detail || "Cancel failed.")}`
        );
      }
    } catch {
      showNotice(cancelFeedback, "err", "Network error while cancelling reservation.");
    }
  }

  // Stats
  async function loadStats() {
    hideNotice(statsFeedback);
    try {
      const res = await fetch("/stats", { credentials: "same-origin" });
      const data = await res.json();
      statSearches.textContent = data.searches ?? 0;
      statQueries.textContent = data.databaseQueries ?? 0;
      statHits.textContent = data.cacheHits ?? 0;
      statMisses.textContent = data.cacheMisses ?? 0;
    } catch {
      showNotice(statsFeedback, "err", "Could not load /stats.");
    }
  }

  // Event listeners
  navButtons.forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  searchForm.addEventListener("submit", (e) => {
    e.preventDefault();
    searchRooms();
  });

  closeBookingBtn.addEventListener("click", () => {
    bookingCard.hidden = true;
    state.selectedRoom = null;
    document.querySelectorAll(".room-card").forEach((el) => el.classList.remove("is-selected"));
  });

  document.querySelectorAll("[data-guest]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const [name, email] = btn.dataset.guest.split("|");
      guestNameInput.value = name;
      guestEmailInput.value = email;
    });
  });

  newKeyBtn.addEventListener("click", () => {
    idempotencyInput.value = generateKey();
  });

  bookingForm.addEventListener("submit", submitBooking);

  lookupForm.addEventListener("submit", (e) => {
    e.preventDefault();
    fetchReservation(lookupIdInput.value);
  });

  refreshResBtn.addEventListener("click", () => {
    if (state.currentReservation) {
      fetchReservation(state.currentReservation.id);
    }
  });

  vecCurrentBtn.addEventListener("click", () => {
    const version = state.currentReservation?.version || {};
    specialBasedOnInput.value = JSON.stringify(version);
  });

  vecStaleBtn.addEventListener("click", () => {
    specialBasedOnInput.value = "{}";
  });

  vecClashBtn.addEventListener("click", () => {
    specialBasedOnInput.value = '{"B":1}';
  });

  specialForm.addEventListener("submit", saveSpecialRequest);
  cancelBtn.addEventListener("click", cancelReservation);
  refreshStatsBtn.addEventListener("click", loadStats);

  // Initial load
  renderRecent();
  searchRooms();
})();
