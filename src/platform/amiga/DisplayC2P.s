; Port geometry for AmigaXDev's shared Kalms rectangle adapter for a byte-reversed source
; (src/platform/amiga/kalms, share/kalms-c2p at ff03f55): the guest's mode 13h VGA memory as
; the runtime's RT_PRESENT_PATCH view (pixel o at view[-1 - o], 320 a row), into the AGA
; screen's eight planes (Td3.cpp: 40 bytes a row, planes PLANE_BYTES = 8376 apart). The
; kernel's prefetch reads the four guest bytes below each span (guest RAM past A000:FA00h).
        section code,code
C2P_SOURCE_STRIDE equ 320
C2P_OUTPUT_STRIDE equ 40
C2P_PLANE_STRIDE  equ 8376
C2P_MAX_WIDTH     equ 320
        include "KalmsC2PRectReversed.s"
