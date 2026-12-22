# Four-node firmware qualification and release

All four commissioned nodes passed the sequential V18 bench campaign on December
22. The production source also compiled without generated test hooks. Release
publication and verification of the clean production image are the next steps;
the completed bench results do not mean that production rollout has occurred.

| Board | Permanent Node ID | Saved calibration | Current bench results |
| --- | --- | --- | --- |
| Node 1 | `esp32-d01de2f4e9d4` | `n1-20261125-v1` | [PASS](acceptance/node1-proxy-v18-2026-12-22/success.json) |
| Node 2 | `esp32-7839a3f4e9d4` | `n2-20261126-v2` | [PASS](acceptance/node2-proxy-v18-2026-12-22/success.json) |
| Node 3 | `esp32-986aa3f4e9d4` | `n3-20261126-v1` | [PASS](acceptance/node3-proxy-v18-2026-12-22/success.json) |
| Node 4 | `esp32-3013a5f4e9d4` | `n4-20261126-v1` | [PASS](acceptance/node4-proxy-v18-2026-12-22/success.json) |

Each node independently passed actual HTTPS manifest/binary OTA through Vercel,
confirmed healthy boot, intentional health-timeout rollback, four post-OTA
stress cycles with three concurrent portal clients, cache invalidation, client
abort recovery, and a 256-valid/zero-invalid journal. Every node retained its
original thirty protected local records byte-for-byte. Its queue reached zero,
then maintained sixty seconds of fresh cloud reporting with at most two pending
records. All four were online in the [final bench dashboard checkpoint](acceptance/node4-proxy-v18-2026-12-22/fleet-complete-checkpoint.json).

Nodes 1–2 have independent Atlas queries proving thirty protected IDs once each.
Nodes 3–4 used complete authenticated Atlas-backed daily exports while the
independent connector was unavailable; all twenty exported fields were unchanged
and matched the available original local fields. Transient OTA stalls and one
recovered Node 3 portal-client reset remain in the evidence. No acceptance
threshold was weakened. See the [full chronology and limitations](MULTITAB-JOURNAL-AND-OTA.md).

The accepted production source SHA256 is
`a22b8ae7a97539d7e12db35b899716281a13652d1c7c4e34f46fc3c8cfe6e337`.
The healthy bench version is `2273e52bb225dc6144d1ab79c047f550a78f05c7`;
it is a test identifier, not the finalized production release commit.
The production source has a 12 KiB upload-task stack, bounded ten-record portal
cache, transport admission control and journal diagnostics. The production
build excludes the RAM-only fixture selector and forced-health-failure hooks.

The temporary pinned acceptance reference has been blanked in production and
preview settings. Production dashboard deployment
`dpl_EJy73ZbeX8PepDdgKWt7nf2JBmEg` applies that configuration. The
[live cleanup check](acceptance/node4-proxy-v18-2026-12-22/test-channel-closed.json)
verified that the canonical test endpoint returns 404 and the previous stable
manifest remains available. Older immutable test deployments are historical
evidence; devices use the canonical production URL.

The existing GitHub Actions workflow builds on finalized `main` pushes that
change `firmware/**` or its release workflow. It embeds the main commit SHA,
publishes the binary, then switches `firmware-latest/manifest.json`. Documentation
only commits do not flash nodes. Nodes poll automatically at 15 minutes plus up
to 30 seconds after a successful check; failed checks retry at two minutes plus
up to 30 seconds. Keep every board powered and connected during rollout.

For a release, verify the Actions result, manifest version/size/SHA256, and actual
device versions/calibration/fresh cloud reporting. Where USB is available,
`status` reads identity and `ota-check` requests the normal production check;
neither requires reopening the setup portal or rewriting settings. Discover the
current COM port and require an exact Node ID match first. Never use bench
rollback fixtures as the shared fleet manifest.

Settings, Wi-Fi credentials and calibration remain persistent across these
updates. ADXL345 wiring remains SDA→GPIO21, SCL→GPIO22, VCC→3V3, GND→GND. USB
port numbers are temporary observations, not board identities. Setup, password
changes, node addition/removal and recovery are covered in the
[operating manual](OPERATING_MANUAL.md), [operations guide](OPERATIONS.md), and
[troubleshooting guide](TROUBLESHOOTING.md).

This qualification supports a monitored pilot. Precisely timed flash-write
interruption, measured brownout and endurance certification remain unverified
with the available USB-only equipment. Do not treat ordinary unplugging or the
intentional health-timeout test as those missing physical tests.
