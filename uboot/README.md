# U-Boot comparison chain

Separate measurement line: U-Boot SPL -> OpenSBI -> U-Boot proper -> Linux, timed with U-Boot bootstage (`CONFIG_BOOTSTAGE`, stash + FDT handoff). Its numbers live in their own budget table and are never merged with the EDK II main line (different firmware, different method).

Status: spike scheduled for the end of W3.
