# FortiManager inventory

[← README](../README.md) · [Installation](installation.md) · [Authentication](authentication.md) · [Monitoring](monitoring.md) · [Development](development.md)

The HW/SW inventory shows FortiManager devices under **Software > Applications > Fortimanager**, grouped by ADOM and FortiGate. FortiAPs, FortiSwitches, FortiExtenders and cluster members appear beneath their associated device when FortiManager provides the necessary information. Access devices without a reported parent appear under **Unassigned**.

## Setup

1. Enable HW/SW inventory for the FortiManager host in Checkmk.
2. Give the API account read access to the ADOMs, device configuration and controller status to be inventoried.
3. Run the inventory and open the host's inventory tree.

ADOMs excluded in the special agent rule are also excluded from the inventory. Increase the data source timeout if collection takes longer than the configured limit.

## Inventory data

The agent collects the ADOM device list, configuration objects and cached controller status. Available fields depend on the device and the API response.
| Inventory field | FortiAP | FortiSwitch | FortiExtender |
| --- | --- | --- | --- |
| Name | `name` or `wtp-id` | `name` or `switch-id` | `ext-name` (alias), then `name` or `id` |
| IP address | Configuration or controller status | Configuration or controller status | Configuration or controller status, including `system.ip_address` |
| Firmware version | Configuration or controller software version | Configuration or controller OS version | Controller firmware for `fex`, with software and configuration fallbacks |
| Serial number | `sn`, `serial` or `wtp-id` | `sn` or `serial` | `sn`, `serial` or `id` |
| Model | Platform lookup, configuration or firmware identifier | Configuration or controller platform | Platform catalog, configuration or controller model |

For FortiExtender, the row key is the displayed name. The remaining columns
are IP address, model, serial number and firmware version when available.
For example, an extender with alias `branch-fex` and parent `gate` appears
under **gate → FortiExtender** as **branch-fex**.

When the controller returns both `fex` and `fem` versions, the inventory uses
the extender firmware from `fex`. If unavailable, the agent checks the
controller's software version fields and retains a valid configuration
version if needed. It omits the version when no usable value exists.
For serial numbers starting with `FXE11F`, a missing model or the generic
`E11F` or `FortiExtender-E11F` label maps to `FortiExtender-101F-EA`.

## FortiSASE connectors

For a connector named `Connector_to_FortiSASE` in the `root` ADOM, open
**Software > Applications > Fortimanager > root > FortiSASE > Connector_to_FortiSASE**.

| Source | Inventory fields |
| --- | --- |
| Device record | Firmware |
| Scoped connector status | SASE version, FortiClient version, EMS serial, FortiCloud ID and SPA hubs |

The agent preserves zero values and omits unavailable fields. If the status query fails,
firmware remains visible when supplied by the device record.
The [connection service](monitoring.md#fortisase-fabric-connector) uses the device
record independently of the SPA hub count.

## Collection and troubleshooting

For FortiAP, FortiSwitch and FortiExtender, the agent makes up to six read-only requests
per monitored ADOM for configuration and cached controller status, two per
device type. FortiAP may require one additional platform lookup per ADOM.
In **Admin user** mode, the agent can also query the GUI platform catalog
once per run for FortiAP and FortiExtender model names.

If a FortiExtender is missing, check read access to both paths for its ADOM.

- Configuration: `/pm/config/adom/<ADOM>/obj/extension-controller/extender`
- Controller status: `/pm/config/adom/<ADOM>/_controller/status/fex`

Check the configuration's `scope member` and the controller's `dev` field
if a device appears under **Unassigned**. Compare the device identifiers
when status fields are missing. Controller data can be stale. Check the
agent output for configuration and status errors. A failed GUI catalog
lookup leaves the other model sources available.

The field mapping is covered by offline tests using FortiManager responses.
