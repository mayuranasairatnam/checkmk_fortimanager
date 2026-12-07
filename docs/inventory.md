# FortiManager inventory

[← README](../README.md) · [Installation](installation.md) · [Authentication](authentication.md) · [Monitoring](monitoring.md)

The HW/SW inventory shows FortiManager devices under **Software > Applications > Fortimanager**, grouped by ADOM and FortiGate. FortiAPs, FortiSwitches and cluster members appear beneath their associated device when FortiManager provides the necessary information. Access devices without a reported parent appear under **Unassigned**.

## Setup

1. Enable HW/SW inventory for the FortiManager host in Checkmk.
2. Give the API account read access to the ADOMs and device configuration to be inventoried.
3. Run the inventory and open the host's inventory tree.

ADOMs excluded in the special agent rule are also excluded from the inventory. Increase the data source timeout if collection takes longer than the configured limit.

## Inventory data

The agent collects the ADOM device list, configuration objects and cached controller status. Available fields depend on the device and the API response. FortiAP and FortiSwitch fields include:

| Inventory field | FortiAP source | FortiSwitch source |
| --- | --- | --- |
| Name | `name` | `name` or `switch-id` |
| IP address | `local_ip`, `ip_address` or `connecting_from` | `local_ip`, `ip_address` or `connecting_from` |
| Firmware version | `software_version` or `version` | `os_version` or `version` |
| Serial number | `sn` or `wtp-id` | `sn` or `serial` |
| Model | Configuration, platform lookup or firmware platform identifier | Configuration `platform` |

The agent keeps only selected inventory fields in its output.

## Collection and troubleshooting

The agent makes up to four additional read-only requests per ADOM for access-device configuration and status, plus a FortiAP platform lookup when needed. FortiManager caches controller status, so it may not reflect the current device state.

If a device or field is missing, check the API account's permissions and the data returned for its ADOM. Configuration, status and model-lookup errors are recorded in the agent output. Also check device associations and pagination in the target environment.

The field mapping is covered by offline tests using FortiManager responses. The complete plugin and inventory presentation have not yet been verified on a live Checkmk site.
