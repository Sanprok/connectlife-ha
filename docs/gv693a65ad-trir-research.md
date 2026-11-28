# Gorenje GV693A65AD / 015-dishwasher-50.2t: TRIR capability investigation

Date: 2026-11-28. Tested against Home Assistant ConnectLife 1.1.1 and Python connectlife 0.15.0 (upstream release). This report contains no account credentials, device IDs or raw diagnostic export.

## Evidence

- Device-specific static and system queries and self-check returned resultCode 0 in the Home Assistant diagnostics; status list was not cached. Eight program IDs (0–7) were returned. No ID 8 in this variant.
- A separate, short-lived authenticated TRIR session on the existing HA host successfully logged in and read one appliance. Original GET /clife-svc/get_property_list for type 015, feature dishwasher-50.2t returned gateway 101001 (Signature check fail). A single POST to the same metadata-only endpoint returned HTTP 405. No appliance-control request was sent.
- TrirConnectLifeApi overrides gateway URL and signing but inherits get_property_list and request transport. Its instance points to clife-ru2-gateway.hijuconn.com. GET differs from the successful POST diagnostic endpoints.
- Upstream v0.15.0 tests cover the international GET request and the TRIR endpoint routing, not live TRIR acceptance of the property-list call.
- Root cause of signature rejection is unconfirmed. No signature workaround, authentication change, or production library patch was applied.
- Home Assistant remained running, dishwasher state idle, program eco, cycle counter 0 after the probe.
- The upstream public 015-dishwasher-60.2 property-list dump has an empty properties array. A different 60.2 user's diagnostic report did contain writable delay fields. Neither is proof of this variant's command schema.

## Sources

- https://github.com/oyvindwe/connectlife/pull/67
- https://github.com/oyvindwe/connectlife/pull/80
- https://github.com/oyvindwe/connectlife/pull/95
- https://github.com/oyvindwe/connectlife/releases/tag/v0.15.0
- https://github.com/oyvindwe/connectlife/blob/v0.15.0/dumps/property-lists/015-dishwasher-60.2-property-list.json
- https://github.com/oyvindwe/connectlife-ha/issues/665#issuecomment-6111062719
- https://github.com/oyvindwe/connectlife-ha/issues/665#issuecomment-6111370404
- https://github.com/oyvindwe/connectlife-ha/issues/645

## Development decisions

- Keep the existing working TRIR integration. Do not retry speculative signatures, use other region credentials, or change authorization.
- Treat device-specific static/system data as capability evidence, not proof of writable commands. Do not infer identical capabilities from a shared feature code.
- For this variant, filter program ID 8 and restrict speed mode to IDs 1, 2, 3. Preserve upstream support for other variants.
- Static data advertises delay 1–24 hours and auto-door-open; system data reports these options for program IDs 0–6, not self-clean ID 7. Permanent remote start and silence-on-demand are advertised. Their actual command behavior is not yet verified.
- Upstream #665 documents setting delay via two properties in one update on 60.2 and pressing Start separately. Clear via both fields set to zero. This is a candidate for later supervised validation on 50.2t, not a confirmed implementation for this machine.
- Enable useful read-only observations and prepare a dashboard and recorder-based cycle accounting before the first normal wash. Temperature is unverified (raw idle value 0). Do not enable unsupported feature controls or service/calibration operations.
- A verified fix for the TRIR metadata query requires an authoritative request contract or upstream confirmation. Report minimal reproducible evidence upstream separately if requested. No need to block dashboard development on that optional endpoint.
