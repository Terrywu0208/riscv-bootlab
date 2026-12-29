/** @file
  BootMarkDxe - serial boot-timestamp marker driver for riscv-bootlab.

  This driver's only job is to make one point in the DXE phase externally
  observable: when the DXE dispatcher runs this driver's entry point, the
  driver reads the platform performance counter (TimerLib, which on
  RiscVVirt is the RISC-V time CSR via RiscV64CpuTimerLib) and writes a
  fixed-format line straight to the serial port with SerialPortLib:

      BOOTMARK,ENTRY,<counter>
      BOOTMARK,READY,<counter>

  SerialPortLib is used instead of DebugLib on purpose: DEBUG() output is
  compiled out of RELEASE builds, while these markers must also exist in
  the RELEASE firmware this project measures.

  The driver claims nothing about any other boot phase. It marks its own
  dispatch - ENTRY when its entry point starts, READY after it has
  installed its (dummy) protocol interface - and nothing more.

  Copyright (c) 2026, riscv-bootlab project. All rights reserved.
  SPDX-License-Identifier: BSD-2-Clause-Patent
**/

#include <Uefi.h>
#include <Library/UefiDriverEntryPoint.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/TimerLib.h>
#include <Library/SerialPortLib.h>
#include <Library/BaseLib.h>
#include <Protocol/BootMark.h>

//
// Emit "BOOTMARK,<Tag>,<Counter>\r\n" on the serial port.
// The counter is rendered by hand (no PrintLib) to keep the driver's
// library surface - and therefore its own footprint on the boot it
// measures - as small as possible.
//
STATIC
VOID
BootMarkEmit (
  IN CONST CHAR8  *Tag,
  IN UINT64       Counter
  )
{
  CHAR8   Buffer[48];
  CHAR8   Digits[20];
  UINTN   Pos;
  UINTN   NumDigits;
  UINTN   Index;

  Pos = 0;
  for (Index = 0; Tag[Index] != '\0'; Index++) {
    Buffer[Pos++] = Tag[Index];
  }

  Buffer[Pos++] = ',';

  NumDigits = 0;
  if (Counter == 0) {
    Digits[NumDigits++] = '0';
  } else {
    while (Counter > 0) {
      Digits[NumDigits++] = (CHAR8)('0' + (Counter % 10));
      Counter            /= 10;
    }
  }

  while (NumDigits > 0) {
    Buffer[Pos++] = Digits[--NumDigits];
  }

  Buffer[Pos++] = '\r';
  Buffer[Pos++] = '\n';

  SerialPortWrite ((UINT8 *)Buffer, Pos);
}

/**
  Entry point of BootMarkDxe.

  @param[in] ImageHandle  The firmware allocated handle for the EFI image.
  @param[in] SystemTable  A pointer to the EFI System Table.

  @retval EFI_SUCCESS     The markers were emitted and the dummy protocol
                          was installed.
  @retval Others          Protocol installation failed (the ENTRY marker
                          has still been emitted).
**/
EFI_STATUS
EFIAPI
BootMarkDxeEntryPoint (
  IN EFI_HANDLE        ImageHandle,
  IN EFI_SYSTEM_TABLE  *SystemTable
  )
{
  EFI_STATUS  Status;
  EFI_HANDLE  Handle;

  BootMarkEmit ("BOOTMARK,ENTRY", GetPerformanceCounter ());

  //
  // Install the dummy marker protocol: its presence in the handle
  // database is the in-band proof that this driver was dispatched.
  //
  Handle = NULL;
  Status = gBS->InstallMultipleProtocolInterfaces (
                  &Handle,
                  &gBootMarkProtocolGuid,
                  NULL,
                  NULL
                  );
  if (EFI_ERROR (Status)) {
    return Status;
  }

  BootMarkEmit ("BOOTMARK,READY", GetPerformanceCounter ());

  return EFI_SUCCESS;
}
