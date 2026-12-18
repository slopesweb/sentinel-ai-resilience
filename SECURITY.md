# Security

Review the current main branch. Never post real inventories, incident records, credentials or exploitable details publicly. Use GitHub private vulnerability reporting if enabled. If unavailable, request a private contact in an issue without technical details. Share a minimal synthetic reproduction and affected revision privately.

The checker relies on the local runtime, input integrity and human judgment. Keep recovery access and audit records outside the reviewed agent's authority.

S002 stores normalized inventories and a dashboard in plaintext. Keep state outside repositories and restrict it to the operator. See [monitor integrity limits](MONITOR.md#check-integrity). Share only synthetic reproductions.

Blackout exercises use only trusted local code and synthetic inputs. Keep output directories private. The fault target is the dedicated child process created by the exercise. Never adapt the fixture to target existing process IDs or live databases. See [Blackout boundaries](BLACKOUT.md#boundaries-and-reproduction).

## EXTUTIL

[extutil.com](https://extutil.com/) · [slopesweb@gmail.com](mailto:slopesweb@gmail.com) · [WhatsApp +55 77 99944-8117](https://wa.me/5577999448117)
