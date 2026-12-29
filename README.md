# API-based Checkmk Plugin for FortiManager

[<img src="docs/assets/octicons/download-16.svg" width="16" height="16" alt=""> Download MKP](https://github.com/networkautomation-ch/checkmk_fortimanager/releases/latest) · [<img src="docs/assets/octicons/book-16.svg" width="16" height="16" alt=""> Installation](#installation)

[<img src="docs/assets/octicons/bug-16.svg" width="16" height="16" alt=""> Report a Bug](https://github.com/networkautomation-ch/checkmk_fortimanager/issues/new?title=Bug%3A%20) · [<img src="docs/assets/octicons/light-bulb-16.svg" width="16" height="16" alt=""> Request a Feature](https://github.com/networkautomation-ch/checkmk_fortimanager/issues/new?title=Feature%3A%20) · [<img src="docs/assets/octicons/git-pull-request-16.svg" width="16" height="16" alt=""> Contribute](CONTRIBUTING.md)

---

Author: **Mayuran Asairatnam** · Package: **check_fortimanager** · Version: **1.0.5**

Monitor FortiManager with a native Checkmk special agent.
The agent runs on the Checkmk server and queries the FortiManager JSON-RPC API over HTTPS.

## Monitoring scope

Track system information, local interfaces, API health and device counts per ADOM. Admin user mode also reports license utilization, resources and support status.

## Authentication methods

| Service / function | Admin user (default) | API user |
| --- | --- | --- |
| Credentials | API user name and password | API token only |
| FortiManager Interface &lt;port&gt; — admin state, alias, type, IP and configured speed | Yes | Not collected |
| Interface link state | When the faceplate reports link status | Not collected |
| Inbound and outbound traffic graphs | After two byte counter samples | Not collected |
| Interface utilization (%) | With traffic rates and a numeric faceplate speed | Not collected |
| RX and TX packet rates | With packet counters | Not collected |
| FortiManager System Summary — hostname, platform model and HA mode with local and peer serial numbers in the summary and details | Yes | Yes |
| FortiManager System Version | Yes | Yes |
| FortiManager Device Groups — used, maximum, free, utilization and configurable state at full capacity | Yes | Yes |
| FortiManager FortiSASE Fabric Connector &lt;ADOM&gt; — management connection | Yes | Yes |
| FortiManager ADOM &lt;Name&gt; Devices — FortiGates, FortiAPs, FortiSwitches, FortiExtenders and FortiSASE connectors | Yes | Yes |
| FortiManager API — query status | Yes | Yes |
| FortiManager Device License | Yes | Not collected |
| FortiManager Resources — CPU, memory and disk | Yes | Not collected |
| FortiManager Support — status and expiration | Yes | Not collected |
| ADOM exclusions | Yes | Yes |
| Graphs for collected metrics | Yes | Yes; device group utilization and per-ADOM device counts |
| Session login / logout | Yes | No; Bearer token |
| `/gui/sys/` queries through the GUI proxy | Yes | No |

Only **Admin user** reads local port configuration through JSON-RPC and requests `/gui/sys/faceplate` over HTTPS. A speed of `Auto` allows
traffic graphs when byte counters are available, but gives no link capacity
for calculating utilization. MAC addresses and duplex appear only when the
appliance reports them. **API user** skips interface collection and discovery.
See [interface monitoring](docs/monitoring.md#monitoring-scope-and-services).

API user mode skips GUI queries and does not discover the three dependent
services. After switching an existing host to **API user**, run **Rescan →
Remove vanished services** to remove them. The [authentication guide](docs/authentication.md)
explains credentials, permissions and session handling.

## Installation

1. Download and enable the MKP under **Setup → Maintenance → Extension packages**.
2. Create the monitoring host with **Configured API integrations, no Checkmk agent**.
3. In **Setup**, search for **FortiManager**, create an integration rule and restrict it to the host.
4. Enter the required credentials and review the monitoring scope and connection settings.
5. Save the rule, activate changes, run service discovery and accept the services.

See [installation](docs/installation.md) for the exact fields and defaults,
[authentication](docs/authentication.md) for account permissions, and
[monitoring](docs/monitoring.md) for services and thresholds.

Compare the discovered ADOMs and device counts with FortiManager.
When upgrading to 1.0.5, rescan the host and replace the vanished **FortiManager System Max Number of Device Groups**
service with [FortiManager Device Groups](docs/monitoring.md#device-groups).
Remove the vanished HA Mode, Hostname, Platform Type and Serial Number services.
Remove the vanished **FortiManager ADOM** service. Keep the individual ADOM device services.
Accept **FortiManager System Summary**, refresh [host labels](docs/monitoring.md#host-labels) and activate the changes.

## Compatibility and validation

- **Checkmk:** 2.4 and 2.5
- **Requirements:** Python 3.
- **Compatibility:** GUI data availability depends on firmware and account permissions.
- **Validation:** The plugin includes automated offline tests. The maintainer verified it in Checkmk using a real device or live service.

## Tested environments

| Component | Tested versions |
| --- | --- |
| FortiManager | 7.6.7, 7.6.8, 7.6.9 |
| Checkmk | 2.4, 2.5 |

## Documentation

| Guide | Contents |
| --- | --- |
| [Installation](docs/installation.md) | Host setup, connection settings, discovery and ADOM exclusions |
| [Authentication and API access](docs/authentication.md) | Admin/API users, permissions, endpoints, credential protection and errors |
| [Monitoring reference](docs/monitoring.md) | Services, metrics, thresholds, license calculations and graphs |
| [HW/SW inventory](docs/inventory.md) | FortiSASE connectors, managed devices and access devices by ADOM |
| [Development](docs/development.md) | Source layout, offline tests, MKP builds and CI releases |

## Contributing and license

This project is independently developed and maintained. It is not affiliated with, sponsored by, or endorsed by the vendors of the products it integrates with.

See the [Contributing Guidelines](CONTRIBUTING.md) and [Code of Conduct](CODE_OF_CONDUCT.md).

Licensed under [GPL-2.0-or-later](LICENSE). Copyright (C) 2026 Mayuran Asairatnam.
The MKP includes the license text. Device and service subscriptions are separate.
This software is provided without warranty.

[GitHub Octicons](https://github.com/primer/octicons) are licensed under [MIT](docs/assets/octicons/LICENSE).
