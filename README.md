# PadRunner

Find the pad, log the miles. Texas wells on a satellite map from daily Railroad Commission data, plus a
drive log for taxes.

Every new Texas drilling permit on a satellite map, updated every morning straight
from the Railroad Commission. One tap opens Google Maps navigation to the pad.

Built for completion crews: a well shows up the day after its permit is approved,
long before the rig moves off and the frac crew shows up.

## What it does

- **Daily RRC data.** A free GitHub job downloads the RRC's nightly drilling-permit file just after
  midnight, with a 5 AM catch-up run in case the RRC posts late, and fills missing locations from
  the RRC county well maps.
- **Coordinates you can trust.** The RRC publishes in NAD27; the app converts to GPS
  (WGS84). Uncorrected, NAD27 points land ~40 m off in the Permian.
- **Satellite map** (Google hybrid / satellite / road). White dot = well, green = SWD / injection,
  blue = water supply, gray = other. SWD is detected from the RRC well type and "SWD"/"disposal" in the lease name.
  Horizontal wells show the lateral (surface → bottom hole) when zoomed in.
- **Search** by API (full or partial), lease, operator, permit #, county or `lat, long`.
- **History**: every well you navigate to or check in at ("✓ Here", or automatically when you arrive), grouped by day.
  date or nearest to you. Badge shows what's new since you last looked.
- **Well card**: API, permit, issued & spud dates, type, depth, county, district,
  "6.6 mi N of Big Spring", survey/section/block/abstract, surface and bottom-hole coordinates,
  lateral length. Buttons: **Navigate** (Google Maps, Waze or Apple Maps), Save, Share,
  open in Google satellite, private notes (gate codes, which turn).
- **My pins** for turn-offs, gates and cattle guards: long-press the map, or drop a pin
  where you're standing.
- **Drive log for taxes**: the first time you tap Navigate, the app asks "Log this drive for taxes?"
  with **Log round trip** (to the well and back), **Log one way**, or **Not now** (asks again in a week).
  The choice is remembered. The trip is logged right away with the route miles from where you are
  (Google Directions when the Maps key is set, otherwise a straight-line x 1.3 estimate); round trips
  fill the return miles with the same number. Everything is editable.
  The Drives tab shows a big running total of the year's work miles at the IRS rate (2026: 72.5¢ Jan–Jun,
  76¢ from Jul 1, or your own rate), this month's trips by day, and earlier months collapsed under a
  header with total miles. Each entry shows date, miles to the wellsite and return miles, and a
  "+ Add fuel receipt" button that opens the camera; tap it to expand well, operator, API, your
  profile (name, LLC, vehicle), notes and receipts. "+ Missed drive" and CSV/receipt-photo export.
  Receipt photos are stored on the phone (not in the JSON backup).
- Works like an app: "Add to Home screen", opens offline with the last data.
- Saved wells, notes and pins stay on your phone (export/import backup in More).

## Set it up (about 20 minutes, free; easiest on a computer)

### 1. Put the code on GitHub
1. Make a free account at github.com.
2. New repository → name it `padrunner` → Public → Create.
3. "uploading an existing file" → drag in **everything inside this folder**,
   including the hidden `.github` folder → Commit.
   (If your computer hides `.github`, create the file `.github/workflows/daily.yml`
   in GitHub with "Add file → Create new file" and paste its contents.)

### 2. Turn on the website
Settings → Pages → Source: *Deploy from a branch* → Branch `main`, folder `/docs` → Save.
After a minute your app is at `https://YOURNAME.github.io/padrunner/`.

### 3. Run the first data update
Actions tab → enable workflows if asked → "Daily RRC permit update" → **Run workflow**.
It takes 2–4 minutes. After that it runs by itself every morning.
If it fails, open the run and download **rrc-debug** (a screenshot of the RRC page),
then send it to Claude to adjust the downloader.

### 4. Get a Google Maps key (for the satellite map)
1. console.cloud.google.com → create a project.
2. APIs & Services → Library → enable **Maps JavaScript API**.
3. Credentials → Create credentials → API key.
4. Edit the key → *Website restrictions* → add `https://YOURNAME.github.io/*`
   → API restrictions → Maps JavaScript API → Save.
5. In GitHub, edit `docs/config.js` and paste the key in place of `PASTE_YOUR_GOOGLE_MAPS_KEY_HERE`.

Google asks for a billing account; personal use like this normally fits inside the free
monthly allowance (check Google's current Maps pricing). Search, lists, saved wells and the
Navigate button all work even without a key.

### 5. Put it on your phone
Open your app link in Chrome → ⋮ menu → **Add to Home screen**.

## Files

| Path | What it is |
|---|---|
| `ingest/rrc_download.py` | Fetches the RRC daily file from mft.rrc.texas.gov |
| `ingest/rrc_ingest.py` | Parses the fixed-width RRC records, keeps "first seen" dates, writes the app data |
| `ingest/geo.py` | NAD27 → WGS84 conversion |
| `ingest/tx_counties.py` | RRC/FIPS county codes |
| `docs/` | The phone app (plain HTML/JS, no build step) |
| `data/permits.json` | Running permit database (kept in the repo) |
| `.github/workflows/daily.yml` | The daily job |
| `tests/` | Synthetic sample file + headless browser test |

Run locally: `python ingest/rrc_ingest.py --input <rrc file or zip>` then
`python -m http.server -d docs` and open http://localhost:8000.

## Good to know

- Permit locations come from the operator's plat. They're usually right on the pad
  but always eyeball the satellite image; brand-new pads may not be on imagery yet.
- The map keeps the last 2 years of permits (permits expire after 2 years); change with
  `--keep-days`.
- Data is public record from the Railroad Commission of Texas.

## Ideas for next versions
- **Pending permits** (RRC file updated twice a day) to see wells before approval.
- **Completion filings (W-2/G-1)** to mark wells already completed.
- Spud alerts / push notification for an operator or area you follow.
- Shared pins and lease-road notes for your whole crew.
- New Mexico (OCD map service) and North Dakota (NDIC daily report).
