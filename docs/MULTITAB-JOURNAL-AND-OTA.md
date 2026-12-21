# Concurrent setup clients, journal diagnostics and individual OTA acceptance

Work continues on `codex/node1-tls-memory-fix`; the shared stable manifest and
`main` remain unchanged. [Earlier sequential results](FLEET-V12-ROLLOUT-2026-12-20.md)
cover controlled single-client acceptance, not concurrent-client reliability or
complete HTTPS binary OTA acceptance.

## Problem and changes

The old page polls status and thirty flash records every three seconds even in
hidden tabs. Earlier concurrent load produced Wi-Fi receive-buffer allocation
failures and one journal scan with 255 valid/one invalid record. Later successful
scans do not explain that failure. Closing tabs isolated tests; it was not a fix.

V14 pauses hidden-page polling and cancels active fetches. Visible pages request
ten records and wait five seconds after completion. Busy responses cause bounded
retry delays. Settings load once; browser history restoration resumes polling.

The recent endpoint still defaults to thirty records; `limit=1..30` selects a
smaller response and invalid limits return 400. Full `/log` downloads remain
available. Both log endpoints have a shared two-second admission cooldown,
including after aborted responses. Busy requests return 503 with `Retry-After: 2`.

Flash-heavy responses and journal scans acquire the transport budget, release
reusable cloud TLS state and exclude handshakes while reading. Certificate
verification remains enabled. Filesystem locking remains per record so workers
are not blocked behind an entire scan. Diagnostics retain up to four failure
paths, expected/actual/read lengths, reasons and heap measurements. Transport
contention is an incomplete diagnostic; read/parse failures remain failures.

## Procedure

1. Verify actual USB Node ID, calibration, sensor, storage, Wi-Fi, confirmed boot
   and successful cloud reporting. Stop on a mismatch or missing sensor.
2. Capture all 256 acknowledged records and thirty protected IDs/hashes for that
   node. Require restoration of the laptop's original Wi-Fi profile and subnet.
3. Write only the inactive application slot and verify the complete candidate,
   preserved confirmed image and unchanged boot/NVS/partition metadata. Observe
   healthy boot confirmation before acceptance.
4. Run concurrent clients, cloud/manifest TLS, recent/full exports, client abort
   and journal checks. Close unrelated setup tabs when the local prompt appears.
   Three scripted clients reproduce load without browser control.
5. Require complete HTTP bodies, progress from every client, zero allocation or
   TLS-reserve failures, existing stack margins, 256 valid/zero invalid records
   and exact protected hashes. Restart and repeat against the same baseline.
6. After these gates pass, perform scoped actual HTTPS OTA rejection, download,
   confirmation and health-timeout rollback checks on one node at a time. USB
   staging and manifest fetches alone do not count as complete OTA acceptance.
7. Recheck settings/calibration, local hashes, backlog clearance and protected
   event IDs in Atlas. Archive sanitized evidence before the next node.

Use new output directories for every attempt. With the existing Python/PIO
environment available, commands from the project directory are:

```powershell
node scripts/test-portal-poller.cjs
python scripts/test-node1-harness-support.py
python scripts/build-node1-tls-canary.py --node esp32-3013a5f4e9d4 --version fleet-portal-journal-v14 --storage-diagnostics --output .build/NEW_BUILD
python scripts/test-node1-tls-portal.py --node esp32-3013a5f4e9d4 --port COM8 --version fleet-portal-journal-v14 --credentials PRIVATE_AP_JSON --baseline work/BASELINE --output work/NEW_ATTEMPT --cycles 10 --manual-isolation --concurrent-clients 3
```

## Current checkpoint

The embedded scheduler regression test and twelve existing harness helper tests
pass. V14 compiles: 1,243,488 bytes, SHA256
`ff9b947cc85d7ef7779b84b1f86c56cabe5cede429fab2c75cf60ea485929986`.
Node 4's live preflight and 256-record/thirty-ID baseline capture passed with
laptop network restoration. Hardware concurrency acceptance and remaining
per-node OTA checks are pending; this is not a production acceptance claim.

## Troubleshooting and safety

- Local AP tests temporarily disconnect laptop Internet. Wait for automatic
  network restoration. Click the local Continue prompt after closing every
  `192.168.4.1` tab; a chat reply does not click that window.
- On HTTP 503, wait for the advertised retry delay. Reload old setup pages after
  installing V14 to obtain the new polling code; server admission also covers
  clients using old pages. Do not treat 503 as an empty log.
- Stop on allocation failures, invalid journal entries, missing protected IDs,
  unexpected boots, identity/calibration mismatch or failed network cleanup.
  Keep each attempt's evidence, including failures.
- Keep power/wiring unchanged during tests. Disconnect power before fixing
  sensor wiring. USB unplugging cannot establish a measured brownout or a
  precisely timed flash-write interruption; suitable equipment is still needed.
- AP passwords, WLAN XML, tokens and flash/NVS backups stay in ignored `work/`.
  Publish only sanitized evidence. Never update the shared manifest to run an
  individual-node test.

## Operator pause checkpoint

Paused at the operator's request after the first V14 attempt. Node 4 is running
confirmed `fleet-portal-journal-v14`, with its saved calibration and successful
cloud uploads observed after boot. Nodes 1–3 have not been changed in this session.

The concurrent acceptance process crashed with native Tkinter error
`Tcl_AsyncDelete: async handler deleted by the wrong thread` after the local
confirmation and initial export. No complete acceptance evidence was written;
this attempt is incomplete, not a hardware pass. Recovery restored Airtel_2G and
its original IPv4 subnet, removed the temporary WLAN profile and deleted its
private XML. Private recovery evidence is in
`work/node4-multitab-v14-batch1/crash-recovery.json`.

No test process is left running. The next step is to isolate the local Tk dialog
in its own process, preserve startup/recovery context before connecting to the
AP, and retry Node 4's concurrent/journal suite. Only after it passes should
actual per-node HTTPS OTA checks proceed. New OTA bench-selector generation is
a draft in the builder and has not been compiled, installed or tested. The shared
stable manifest and main branch remain unchanged. Source/docs changes are local
and uncommitted at this pause.

## Resume checkpoint

The local confirmation window now runs in a separate process. The serial/HTTP
test process never imports Tkinter, and a cancelled, crashed or unhealthy prompt
returns through normal cleanup. Three regression tests cover isolated process
startup/identity, native failure reporting, and terminating the prompt when the
serial reader fails; all fifteen helper tests pass. Recovery context (original
profile/interface/subnet and temporary profile name, without passwords) is now
written before AP association, so even an abrupt process failure is recoverable.

The first resumed USB preflight stopped on an identity mismatch before issuing
any maintenance command. Read-only discovery found Node 1 on COM7, Node 2 on COM8
and Node 3 on COM5; Node 4 is not currently detected over USB. Port numbers are
not permanent identities. Node 4's test awaits its data-cable connection; no
other node was flashed or reconfigured during discovery.

The read-only [Atlas checkpoint](acceptance/fleet-resume-2026-12-21.json) at about
13:35 IST confirms all four nodes are reporting, with healthy sensor/storage/time
flags, 256 local records each and zero or one pending record. Node 4 still runs
V14. Cloud presence does not provide its USB connection for the acceptance suite.

The optional V15 OTA bench build now compiles (1,244,656 bytes; SHA256
`d1c8cd15a53bb14f9c927ad07db4d453faa64649c8809581679ddb9cd3f26c78`).
It has not been installed or hardware-tested. Its serial fixture selector is
one-shot RAM state, restricted to the separate fixture branch and checked against
the selected Node ID; it does not overwrite saved OTA configuration. No fixture
has been published and no actual OTA acceptance has run in this continuation.

After a long pause, capture a fresh acknowledged baseline for the new test window
because normal bounded-log rotation can expire old records. Keep the earlier
baseline and incomplete attempt unchanged; a new baseline does not demonstrate
retention across the earlier installation or the pause. Within each accepted
test/restart pair, use the same protected IDs and exact hashes throughout.
