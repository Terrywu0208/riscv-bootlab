# Break-and-recover week (W6)

Deliberately induce a **silent boot hang** (candidate causes: remove a
critical DXE driver, corrupt the FDF driver order, or break a device-tree
node), then diagnose and recover using only DEBUG serial output and
source-level reasoning — no guessing, no bisect-by-luck.

The report written here must contain: the injected fault, the exact serial
evidence trail, the hypothesis sequence (including the wrong ones), the
fix, and the time from hang to recovered boot. This exercise backs resume
bullet 3; it is complete only when the full trail is documented.
