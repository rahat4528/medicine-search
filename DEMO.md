# 2-Minute Live Demo Script — Oushudh Khoj (ওষুধ খোঁজ)

## Pre-Demo Reset (15 seconds before presenting)

```bash
make demo-reset
```

Open two browser tabs side by side:
- **Tab 1 (Patient):** http://localhost:3000
- **Tab 2 (Pharmacy Simulator):** http://localhost:3000/sim

*(Ensure `frontend/public/sample_prescription.png` is handy, or use the built-in **"Try sample prescription image"** button.)*

---

## Script (2 Minutes)

### 0:00 – 0:25 | Scan the Sample Prescription
1. In **Tab 1** (switch between **বাংলা** / **EN** in the top bar to show bilingual UI), click **"Try sample prescription image"** (or click **"Scan prescription"** and upload `backend/seed/sample_prescription.png`).
2. Explain: *"The image is processed strictly in memory—never saved to disk, database, or logs—and because handwritten prescriptions are unreliable, we never auto-search."*
3. On the **Confirm** screen, point out the 3 extracted medicines (**Napa 500 mg**, **Sergel 20 mg**, **Azithrocin 500 mg**), the OCR confidence tags, and the **Rx** prescription warning on Azithrocin.
4. Click **"Find nearby pharmacies"**.

### 0:25 – 0:55 | Honest Ranked Results
1. Point out the top cards in **List View** (and toggle **Map View** briefly to show OpenStreetMap pins):
   - **#1 Gulshan 24/7 Seba Pharmacy** (~270 m): **3 of 3 medicines**, **Open now**, `"Confirmed 12–18 min ago"` via Owner.
   - **#2 Banani Life Care Pharmacy** (~610 m): **2 of 3 medicines** (`Azithrocin` is **Likely out**).
   - **Gulshan Avenue Medico** (~295 m): clearly badged **Closed** today.
   - **Gulshan-1 Circle Pharma** (~1.3 km): shows **"Not updated today"** (stale ~32h visitor data).

### 0:55 – 1:25 | Live "Verify now" Ping + `/sim` Reply
1. Click **"Verify now"** on the Results screen. Notice the stale pharmacy card changes to **"Waiting for pharmacy reply..."**.
2. Switch to **Tab 2 (`/sim`)**, select **Gulshan-1 Circle Pharma**, keep **Yes, in stock** selected for all 3 medicines, and click **"Send Reply"**.
3. Switch back to **Tab 1**: within ~3 seconds, the page automatically refreshes and **Gulshan-1 Circle Pharma** jumps up with **3 of 3 Likely in stock** (`Live ping`, `"Confirmed just now"`).

### 1:25 – 2:00 | Hold Request + Directions
1. On **Gulshan 24/7 Seba Pharmacy**, tap **"Hold"**. Point out the honest wording: *"Request to hold. The pharmacy will confirm."* Enter first name (e.g., `Rahim`) and submit.
2. Patient lands on the live **Hold Request Status** screen (`Waiting for pharmacy confirmation`).
3. In **Tab 2 (`/sim`)**, select **Gulshan 24/7 Seba Pharmacy** and tap **"Accept Hold"**.
4. In **Tab 1**, within ~3 seconds the status turns green: **Hold Accepted — pharmacy confirmed**.
5. Tap **"Directions"** to open turn-by-turn map directions before heading out.

---

## Backup Plan (If Camera, Tesseract, or Network Fails)

- **If prescription upload/OCR fails or camera is unavailable:** Click **"Load 3-medicine demo list"** on the Home screen (uses typed autocomplete for `Napa`, `Sergel`, `Azithrocin`), or type any medicine name directly.
- **If network drops mid-demo:** The service worker (`sw.js`) serves the cached app shell and `ResultsPage` displays the cached last search from `localStorage` with an explicit offline banner: *"You are offline. Showing cached availability from your last search."*
- **If running without Docker/PostGIS:** Start backend with `DISTANCE_BACKEND=haversine` and SQLite; every feature—including `/sim`, `/dashboard`, holds, pings, and insights—works identically.
