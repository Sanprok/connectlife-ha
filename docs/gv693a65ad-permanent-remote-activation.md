# Permanent remote start: actual activation observed
2026-11-28: owner located the official remote control level setting in ConnectLife.TRIR and enabled permanent remote start using the official app. HA observed the following transition at 06:41:51 UTC:
- PermanentRemoteStart 1 -> 2
- PermanentRemoteStartConfirmation 1 -> 3
- Remote_control_monitoring_set_commands_actions off -> on (binary mapping)
- Start button unavailable -> available (unknown initial state is normal for a button)
Door was reported open at the time; actual permission must never be treated as proof of a closed door. Machine idle; zero cycles. Persistence after closure, reopening and completed wash still needs observation.
The updated dashboard renders the observed 1/1 and 2/3 states in words, marks other combinations as unverified, and independently checks the door, actual permission and idle state. Existing guarded start is unchanged. Template tests passed for open/closed door, remote off, inactive mode and unverified values; dashboard installed and configuration check passed. No device write, no new schedule armed.
