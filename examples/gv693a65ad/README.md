# GV693A65AD Home Assistant dashboard

Tested with Home Assistant 2026.11.3, ConnectLife HA 1.1.1, TRIR. Native YAML dashboard, no additional frontend dependencies.

The files contain example entity IDs for a kitchen dishwasher. Replace the IDs to match your own entity registry. Add the template and dashboard includes to configuration.yaml (merge with any existing sections):

```yaml
template: !include gv693a65ad-templates.yaml
lovelace:
  dashboards:
    gorenje-dishwasher:
      mode: yaml
      title: Посудомойка
      icon: mdi:dishwasher
      show_in_sidebar: true
      filename: gv693a65ad-dashboard.yaml
```

Enable the read-only sensors listed in enable-sensors.json through Home Assistant entity settings. Do not copy a registry from another installation.

The program selector is restricted to the eight programs advertised by this particular appliance (IDs 0–7). Fast mode is restricted to ECO, one hour and intensive. Both selectors check that the machine is idle before forwarding an explicitly requested select action to the original integration. Start/stop use the native buttons and confirmation prompts. This is a dashboard-level restriction, not a change to the original integration or a security boundary. The original entities and mappings remain unchanged. Other devices with the same controller may have different capabilities.

Temperature and several undocumented properties are raw observations, not validated measurements. No delayed-start, TotalDry or silence write controls are included yet. Graphs show recorder history, not per-cycle accounting. No appliance-control commands have been sent during deployment or the isolated guard checks.

Validation: Home Assistant configuration check passed; both template entities and all 21 newly enabled observations produced state after restart; isolated template rendering verified eight programs, exclusion of AirTech, fast-mode restrictions and blocking changes while running or unavailable. Frontend visual and real wash/control tests remain pending.
