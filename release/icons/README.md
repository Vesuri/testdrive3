# Release icon templates

Base64 keeps the icon templates as text. The drawer and MultiView ReadMe templates
come from Ultima Underworld at `be7b027`. The Installer and game project templates
come from Comanche at `52b582b` (`manifest/references.tsv`).

Packaging sets `APPNAME` on `Install.info`. Installer configures `TestDrive3.inf`
as the installed `TestDrive3.info` project icon with default tool `data/Td3`,
a 16 KiB stack and the player's sound choice in the `TD2` tooltype.
