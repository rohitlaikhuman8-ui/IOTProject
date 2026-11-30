# Two-minute movement capture — November 30, 2026

The operator requested a capture from **19:35:00 through 19:37:00 IST** (start inclusive, end exclusive), corresponding to **14:05:00–14:07:00 UTC**. Existing firmware continued logging normally; no reset, configuration change or firmware update was made.

All four nodes had fresh cloud reports and healthy sensor/storage/time flags during the opening check. The retained dataset contains **96 unique readings: 48 periodic samples and 48 movement events**. All four saved calibration revisions remained in use on production `c0e1dc4`.

| Node | Node ID | Periodic readings | Movement events | Total |
| --- | --- | --- | --- | --- |
| 1 | `esp32-d01de2f4e9d4` | 12 | 10 | 22 |
| 2 | `esp32-7839a3f4e9d4` | 12 | 12 | 24 |
| 3 | `esp32-986aa3f4e9d4` | 12 | 16 | 28 |
| 4 | `esp32-3013a5f4e9d4` | 12 | 10 | 22 |

The interval uses recorded device capture time where available, with server receipt time as a fallback. All 96 records in this window had a capture timestamp; none required fallback. Both timestamp columns are retained as IST ISO timestamps. The CSV also includes Node/event IDs, event kind, movement flag, X/Y/Z acceleration, magnitude, sensitivity-scaled reported value, movement delta, sensitivity, firmware/calibration revisions, boot ID, uptime and reset reason.

This is the existing **10-second periodic telemetry plus movement-triggered logging**, not a continuous 100 Hz waveform acquisition. Movement flags reflect the installed detector and threshold, not independent proof of which physical board the operator intended to move. No amplitude/threshold calibration or controlled mechanical isolation pass is inferred.

## Files and verification

Two UTF-8 CSVs were generated locally under ignored `work/movement-2026-11-30-1935-1937-IST/`: `movement-2026-11-30-1935-1937-IST.csv` contains all 96 readings; `movement-events-only-2026-11-30-1935-1937-IST.csv` contains the 48 movement rows. The original queried JSON and summary are retained there. [Sanitized summary](calibration/movement-capture-2026-11-30.json) records counts, interval and file hashes.

The complete export is **33,943 bytes**, SHA-256 **`9d6873d6640f128ef2e28d03d91cdf3ee27142ff8f81e02ca9b43487de37609f`**. Every record was checked against the half-open interval; duplicate node/event IDs were rejected. An independent Atlas grouped count matched the exported records, and a later count check after allowing for uploads was unchanged. All four nodes contributed twelve periodic readings each. This confirms the selected received records, not permanent retention or exclusion of arbitrarily late future uploads.

The complete file was also copied to the existing private **ESP32 daily data** Google Drive folder. This is a one-time connector export, separate from the Google Apps Script authorization/automatic-trigger work. It does not claim that unattended backups have been activated. File links/readback are recorded in the summary.
