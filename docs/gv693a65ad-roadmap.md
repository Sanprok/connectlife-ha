# GV693A65AD: unified Home Assistant roadmap
Decision, 2026-11-28: owner wants one complete everyday interface. Home Assistant is the target primary UI, ConnectLife.TRIR remains for pairing, official service operations, fallback and any feature not yet verified in HA. Do not treat the earlier decision to omit weekly scheduling as current. Aim for functional parity for this model, not blind replication of generic controller properties.
 
## Current
- Native adaptive dashboard, guarded program selection, start/stop, consumables, configuration entities, local journal, period/program statistics, editable current tariffs, local notifications.
- Permanent remote start activated through official TRIR UI. Actual state transition 1/1 -> 2/3 observed; permission on, door subsequently closed, permission retained. Short reopen/close not separately observed by recorder. Persistence across a completed cycle still pending.
- Delay control candidate installed, not yet tested on the physical machine. No HA weekly schedule armed.
- Official night program available in HA. Separate Silence_on_demand_available=1 is capability evidence only; semantics and allowed command not verified.
 
## Ordered remaining work
1. Compare actual TRIR screens/functions with HA; document exact gaps and keep capability, state observation, verified write, and real acceptance separate.
2. First supervised real wash: validate start, phase, pause if applicable, remaining time, final meter values, journal, automatic door opening, permanent permission across subsequent loading. Observe original app for comparison.
3. Add weekly scheduling in HA: configurable weekdays, time and supported program/mode, master enable initially off, one scheduling owner (disable matching TRIR schedules before enabling HA), no silent retry or catch-up after missed start, check actual door/remote/idle/program conditions, notify on skipped or failed run. Verify command and resulting state with user present before unattended use.
4. Implement supported TotalDry and Silence on Demand controls only after exact commands and enum meanings are established. Prefer observing official UI changes; avoid guessing write properties. If not offered in official UI, distinguish controller capability from verified user feature.
5. Add phone notification targets after Companion registration; retain local HA notifications, avoid duplicates.
6. Final desktop/mobile visual and real wash acceptance; preserve fallback app. Record any remaining vendor-only limitations.
 
No appliance commands or production config changes are part of this roadmap update.
