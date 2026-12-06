| Adapted from Ultima Underworld src/platform/amiga/version.s at be7b027 (manifest/references.tsv).
| AmigaOS version string for Test Drive III.
|
| AmigaDOS Version finds this by scanning the load image for the "$VER: "
| marker; no code references it. SHF_GNU_RETAIN keeps the otherwise
| unreferenced section alive through --gc-sections.
|
| Keep the date hardcoded so identical source trees produce identical builds.
	.section .rodata.version,"aR"
	.balign 2
	.asciz "$VER: Test Drive III 0.1 (06.12.2026)"
	.balign 2
