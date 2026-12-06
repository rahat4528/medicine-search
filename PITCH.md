# Hackathon Pitch — Medicine Search (Oushudh Khoj / ওষুধ খোঁজ)

## 5-Minute Pitch Script

1. **The Story (0:00–0:50):**  
   At 11:30 PM in Dhaka, a parent walks out of a clinic with a 3-medicine prescription for a feverish child. Every neighborhood pharmacy is an independent shop with no shared inventory. They visit 4 pharmacies—spending 45 minutes and extra fare—only to find two medicines at one shop and the antibiotic closed down the street.

2. **The Product & Honest Design (0:50–1:40):**  
   **Oushudh Khoj** ("Know before you go") lets patients type medicines or snap a prescription, confirm the list, and immediately see which nearby pharmacies likely have every item, when that stock was last confirmed, whether the shop is open right now (`Asia/Dhaka`), and—if no single pharmacy has everything—the **best 2-pharmacy split**. Unlike apps that fake live inventory, we score freshness with a 6-hour half-life decay and explicitly label uncertainty.

3. **Live Demo (1:40–3:20):**  
   Walk through the 2-minute script in `DEMO.md`: scan `sample_prescription.png` -> confirm -> inspect 3/3 vs 2/3 vs Closed vs Stale -> click **Verify now** -> reply in `/sim` -> watch live re-rank -> send **Hold** -> accept in `/sim` -> open Directions.

4. **Why Pharmacies Adopt It & How Data Stays Honest (3:20–4:15):**  
   Pharmacies don't need expensive POS hardware: owners update stock in <10 seconds via a magic-link mobile dashboard (`/dashboard`), upload a spreadsheet (`bulk-csv`), or tap Yes/No buttons in Telegram (simulated via `/sim`). Crowd reports are capped below `"Likely in stock"` (`0.55`) and rate-limited to prevent spam, while high-agreement pharmacies earn a positive **Reliable** badge (`>=80%` across `>=10` verifications).

5. **Impact & Future (4:15–5:00):**  
   Every unavailable search logs only an anonymous `1 km` grid cell (`search_events`), powering `/admin/insights` to reveal localized medicine shortages for wholesalers and public health authorities—without storing a single patient account, exact GPS coordinate, or prescription photo.

---

## 6-Slide Outline

1. **Title & Hook:** *Oushudh Khoj (ওষুধ খোঁজ)* — *"Know before you go."* The 11 PM Dhaka pharmacy-hopping problem.
2. **Why Previous Attempts Fail:** Independent shops have no live POS API; fake stock destroys patient trust.
3. **How It Works (Patient Flow):** Type or In-Memory Scan -> Mandatory Confirm -> Freshness-Ranked Results + 2-Shop Split -> Live Ping & 30-Min Hold.
4. **Stock Confidence Engine:** Weighted trust (`Owner 1.0`, `Ping 0.9`, `CSV 0.85`, `Crowd 0.5`), 6h decay, 48h window, crowd-only cap (`0.55`).
5. **Zero-Friction Pharmacy Onboarding:** Magic-link 1-tap dashboard, 5,000-row CSV preview/apply, Telegram bot + `/sim` fallback, Verified & Reliable badges.
6. **Privacy, Safety & Public-Health Impact:** RAM-only OCR, 24h phone purge, `999` emergency banner, `Rx` warnings, anonymous 1 km shortage insights.

---

## Judging Criteria Mapping

| Judging Criterion | How Oushudh Khoj Delivers |
|---|---|
| **Innovation** | Honest time-decayed confidence scoring + real-time "Verify now" human-in-the-loop pings + 2-pharmacy greedy set-cover split. |
| **Social Impact** | Saves critical time and money for families and night-time patients in Bangladesh; anonymous 1 km shortage insights help spot supply gaps. |
| **Feasibility** | Works with zero POS integration and zero external API keys (`LLM_CLEANUP` and `TELEGRAM_BOT_TOKEN` optional); runs on free OSM tiles and Tesseract. |
| **Technical Depth** | FastAPI + PostGIS/Haversine dual distance backend, pg_trgm + RapidFuzz + Bangla transliteration, RAM-only Pillow/Tesseract OCR, background expiry/purge tasks, 45+ backend & frontend tests. |
| **UX & Accessibility** | Mobile-first PWA, EN + বাংলা (`Noto Sans Bengali`) with optional Bangla numerals, offline shell + cached results, icons + text (never color alone), 44px+ touch targets. |

---

## Judge Q&A (Short Answers)

1. **Where does stock data come from?**  
   Four weighted sources: pharmacy owners tapping their magic-link dashboard (`1.0`), live Yes/No replies to "Verify now" pings (`0.9`), bulk CSV uploads (`0.85`), and capped visitor reports (`0.5`). Everything decays with a 6-hour half-life over 48 hours.
2. **What if a pharmacy is wrong or lying?**  
   Crowd reports can contradict stale owner claims, and every card shows the exact confirmation time and source. We also compare pharmacy claims against later hold accept/decline outcomes and visitor reports: honest pharmacies (`>=80%` agreement over `>=10` events) earn a **Reliable** badge, and we never promise a sale before confirmation.
3. **How is privacy protected?**  
   Patients have no accounts—only a random browser `session_id`. Prescription photos and extracted OCR text are processed strictly in RAM and never written to disk, database, or logs. Optional hold phone numbers are automatically purged 24 hours after the hold closes, and demand insights store only a `~1 km` rounded grid cell.
4. **How does this scale to a whole city?**  
   Search uses spatial indexing (`PostGIS GIST` bounding queries or SQL lat/lng bounding box) and `pg_trgm` GIN indexes on `medicines.searchable_text`. Pings are rate-limited to max 3 pharmacies per tap and 1 ping per 15 minutes per shop. Multi-worker scaling only requires pointing SlowAPI's `storage_uri` to Redis.
5. **How would pharmacies be motivated to keep data fresh?**  
   High-confidence, fresh pharmacies rank #1 and earn **Verified** + **Reliable** badges—driving real walk-in patients via Hold requests without any commission fee or POS hardware cost, and taking under 10 seconds per update.
