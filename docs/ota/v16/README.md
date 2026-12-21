# Isolated OTA fixtures

These test images are not a fleet release. Never use this branch as the shared
manifest. Only an explicitly selected USB-connected acceptance image can consume
a one-shot fixture; each manifest names its intended Node ID.

The rollback image deliberately withholds boot confirmation and must return to
the previous confirmed image through the existing three-minute timeout. The
interrupted case closes TLS after 64 KiB of real inactive-slot writes; it is a
software network interruption, not a power-cut or brownout test. Wrong hash and
length cases test ordinary rejection. Build metadata records exact hashes and
source snapshots; forty-character test versions are not Git commit identifiers.
