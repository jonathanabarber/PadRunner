# PadRunner – states not loaded yet

Status as of December 9, 2026. 19 states load automatically every night:
AK, CA, FL, IL, KS, KY, LA, MI, MT, ND, NM, NY, OH, OK, PA, SD, TX, UT, WV.

The states below are not in the app yet. For each one, this file gives the reason and what would get it in.

## What a state needs

To load a state, PadRunner needs one file (CSV, Excel, shapefile or similar) that lists, for every well:

- the API number (10 digits), or another permanent well number the state uses everywhere
- latitude and longitude
- the well's status and type
- ideally: operator, well name, county and key dates (permit, spud, completion, plug)

If a file like that exists but can only be downloaded by a person, the "you upload, it processes" route works.
You download it on a schedule (weekly or monthly) and drop it in the repo, and the existing pipeline does the rest.

## Blocked – the data exists, but the site refuses automated downloads

These are the most valuable states left. Each one needs either a manual download or permission from the agency.

| State | Agency | Problem | Way forward |
|---|---|---|---|
| **Colorado** | Energy & Carbon Management Commission (ECMC, formerly COGCC) | The site returns 403 to automated requests. | Download the statewide well file in a browser and upload it, or email ECMC and ask for a bulk feed or for automated access to be allowed. |
| **Wyoming** | Oil & Gas Conservation Commission (WOGCC) | The data site blocks automated access. | Same as Colorado. |
| **Tennessee** | TDEC, Division of Oil & Gas | The state's map server returns 403 to GitHub's servers. | Download the well data from TDEC's map or data viewer and upload it, or ask TDEC for access. |
| **Arkansas** | Oil & Gas Commission (AOGC) | The map layer has no API numbers, and the full download (AOGC.zip) returns 403 to automated requests. | Download the zip in a browser and upload it. First check that it contains API numbers. |

## Data problems – reachable, but not usable as-is

| State | Agency | Problem | Way forward |
|---|---|---|---|
| **Mississippi** | Oil & Gas Board (MSOGB) | The only public file is a snapshot from July 2025. | Could be loaded now as a one-time "old data" load. Ask MSOGB whether a current export exists. |
| **Alabama** | State Oil & Gas Board (GSA/OGB) | The terms of use don't allow this kind of reuse. | Ask the Board for written permission or a licensed feed. |
| **Indiana** | DNR, Division of Oil & Gas | The data is out of date and has no API numbers. | Ask DNR for a current export that includes API numbers. |
| **Virginia** | Dept. of Energy, Gas & Oil | Wells are keyed by state file number, not API number. | Doable if the app accepts state file numbers as the well ID (the same change Canada needs for its well IDs). |
| **Nebraska** | Oil & Gas Conservation Commission (NOGCC) | The only download is an out-of-date 2024 Access database. | Ask NOGCC for a current export, or load the 2024 data as old data. |
| **Missouri** | DNR, Geological Survey | The public layer (about 10,000 wells, with API numbers) hasn't changed since 2021. | Could be loaded now as a one-time "old data" load. |
| **Arizona** | Oil & Gas Conservation Commission (AZOGCC) | The only public layer (about 1,200 wells) was last updated in 2018, and most statuses are "unknown". | Ask AZOGCC for a current list. There is little drilling, so this is low priority. |
| **Nevada** | Division of Minerals / NBMG | The public layer stops at 2013. | Ask the Division of Minerals for a current list. Low priority. |
| **Oregon** | DOGAMI | The only source is a small spreadsheet (under 100 wells, January 2025). | Could be typed in or uploaded by hand. Low priority. |
| **Idaho** | Oil & Gas Conservation Commission | No public well layer was found. | Ask the Commission. Low priority. |

## Little or no oil and gas activity – not worth pursuing

AL and MS are listed above. The rest have little or no oil and gas production:
CT, DE, GA, HI, IA, MA, MD, ME, MN, NC, NH, NJ, RI, SC, VT, WA, WI.

## Suggested order when you come back to this

1. **Colorado and Wyoming:** biggest payoff. Email both agencies, and in the meantime set up the "you upload, it processes" route.
2. **Mississippi and Missouri:** can be loaded today as old data if you want the coverage.
3. **Tennessee and Arkansas:** manual upload.
4. **Virginia:** once the app accepts non-API well IDs.
5. Everything else: send one email per agency and see who answers.
