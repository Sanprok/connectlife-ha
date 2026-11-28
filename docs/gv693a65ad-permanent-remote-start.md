# GV693A65AD permanent remote start investigation
Date: 2026-11-28. Model GV693A65AD, article 745226, TRIR, controller 015-dishwasher-50.2t.

## Observations
- Original appliance diagnostic: static_data contains PermanentRemoteStartAvailable = "1" (line 478 of supplied diagnostic), status_list contains PermanentRemoteStart = 1 and PermanentRemoteStartConfirmation = 1. This is capability evidence, not proof of working regional UI or the meaning of state values.
- Live local recorder: both raw fields have remained 1 across all four observations, remote-control permission off, door closed, machine idle, total cycle count zero. No observed transition yet.
- Installed integration 1.1.1 has no dishwasher mapping for these fields, exposes generic read-only observations, and no known issue in either upstream repo specifically documents these dishwasher properties. An oven property with a similar name is not evidence for this dishwasher.
- Exact-model English manual (p.22) documents ordinary remote start only: https://www.manualslib.com/manual/3681532/Gorenje-Gv693a65ad.html?page=22
- Manufacturer's related GV693A65UVAD manual (p.24) documents official permanent remote start activation in ConnectLife, cancellation by app/panel and power failure; only models exposing the feature in the app: https://partners.gorenje.com/fts/GetDigitDoc.aspx?docName=939939en.pdf&jezik=en&sifra=745218&tipVsebine=1
- Global ConnectLife release 2.9.0, 2025-07-28, introduced Permanent Remote Start for dishwashers: https://apps.apple.com/us/app/connectlife/id1519398796?platform=watch
- TRIR release notes show Auto Start scheduling but not clear explicit PRS availability: https://apps.apple.com/ru/app/connectlife-trir/id6737792570?platform=watch and https://www.rustore.ru/catalog/app/com.hisense.connectlife.trir

## Next validation
Check official TRIR device UI for the permanent remote start setting. If present, user follows its official confirmation procedure on the prepared appliance. Compare observed raw values and actual permission before/after opening and closing the door, after the next normal cycle and subsequent load. Do not infer the raw enum values or write them directly. Keep the door-closed and actual remote-permission guards; do not override firmware protections or simulate confirmation. If the setting is absent, obtain manufacturer confirmation of regional/model support. No commands were sent during research. No production files or settings changed. No credentials, device IDs or raw diagnostic export included.
