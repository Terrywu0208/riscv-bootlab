/** @file
  BootMark protocol - a dummy marker protocol.

  BootMarkDxe installs this protocol (with a NULL interface) purely so
  that its dispatch leaves a queryable trace in the UEFI handle database.
  The protocol has no members and no consumer; it is not an API.

  Copyright (c) 2026, riscv-bootlab project. All rights reserved.
  SPDX-License-Identifier: BSD-2-Clause-Patent
**/

#ifndef BOOT_MARK_H_
#define BOOT_MARK_H_

///
/// The BootMark protocol GUID. Installed by BootMarkDxe as a marker only.
///
extern EFI_GUID  gBootMarkProtocolGuid;

#endif
