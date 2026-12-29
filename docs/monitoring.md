# Services, metrics and thresholds

[← README](../README.md) · [Installation](installation.md) · [Authentication](authentication.md) · [Inventory](inventory.md) · [Development](development.md)

## Deployment and feature support

The service and metric descriptions below cover the full **Admin user** scope.
**API user** collects system information, ADOM device counts, API status and
FortiSASE connection states when DVMDB supplies them.
See the [service comparison](../README.md#authentication-methods).

## Host labels

**FortiManager System Summary** shows the hostname and local serial number (SN) in the summary and details. For HA, the agent also reads `/sys/ha/status` and lists
distinct peer serial numbers (HA SN) in both places. If that query fails or returns no
peer serials, the local information remains visible and the peer field shows
`unavailable`. Hostname and serial numbers are omitted from host labels.

The HA mode supplies `fortinet/ha_mode`. The platform provides `fortinet/model` and `fortinet/deployment`.
For example, `FMG-VM64` maps to `FMG-VM` and `virtual`. Version remains available
as both a service and the `fortinet/version` label.

## Monitoring scope and services

The special agent reads system, license, support, device and resource
data through HTTPS JSON-RPC and the GUI proxy. It discovers one device-count
service for each monitored ADOM, including ADOMs with a valid empty device list.
Graphs record the exported performance metrics at normal Checkmk intervals.


| Service | Data / performance metrics |
| --- | --- |
| FortiManager FortiSASE Fabric Connector &lt;ADOM&gt; | Management connection only. Up is OK and Down is CRIT. |
| FortiManager Interface &lt;port&gt; | Admin user only. Local port configuration, link status and directional traffic rates when available |
| FortiManager System Summary | Hostname, platform model and HA mode. Summary and details include local and available HA peer serials. |
| FortiManager System Version | FortiManager firmware version |
| FortiManager Device Groups | `fmg_device_groups`, `fmg_max_device_groups`, `fmg_free_device_groups`, `fmg_device_groups_utilization` |
| FortiManager Device License | `used_devices`, `licensed_devices`, `free_devices`, `utilization_percent` |
| FortiManager ADOM &lt;Name&gt; Devices | `devices`, `fmg_fortigates`, `fmg_fortiap`, `fmg_fortiswitch`, `fmg_fortiextender`, `fmg_fortisase` |
| FortiManager Support | API status, expiry date, `fmg_support_days` |
| FortiManager Resources | `fmg_cpu_percent`, `fmg_disk_percent`, `fmg_memory_percent`, `fmg_memory_used`, `fmg_memory_total`, `fmg_memory_free` |
| FortiManager API | Additional service for query errors and failed logout |

System Summary shows hostname, platform model and HA mode. System Version remains
a separate service. Resources are displayed
in one combined service. Hardware/software inventory is available for devices returned by the API; see [inventory](inventory.md).

Historical graphs use Checkmk's normal recording from the start of monitoring.
Existing FortiManager time series are not imported. The package contains metric
definitions, combined and individual graphs, and a license perfometer.

**Local interfaces.** After upgrading, run service discovery and replace the old
`Interface <port>` services with `FortiManager Interface <port>`. Update any
service name filters and activate changes. The renamed services may start
new time series. The agent joins
local JSON-RPC configuration and HTTPS faceplate records by port name.
Admin user mode discovers active links. When the entire faceplate is unavailable,
enabled ports remain discoverable and report UNKNOWN for the link. A monitored link that goes down
becomes CRIT. An unavailable interface query produces a warning on the API
service if the other queries succeeded. API user mode skips both interface queries. After upgrading token hosts,
run service discovery, remove vanished interface services and activate changes.

Two samples are required after discovery or a counter reset. The check treats
`received` and `sent` as cumulative bytes and graphs both directions with automatic SI scaling (bit/s, kbit/s, Mbit/s or Gbit/s).
It reports utilization only with a numeric faceplate speed. `Auto` gives no
capacity. MAC address, duplex information and packet rates depend on the
fields the appliance supplies. No SSH or SNMP access is used for interfaces.

### Device groups

**FortiManager Device Groups** combines the maximum from `/sys/status` with the
number of groups of type `normal` across all visible ADOMs, including those excluded
from device monitoring. Default, automatic, cluster and fabric groups are skipped.
The account needs access to every ADOM for an appliance-wide count. Compare the
result with `diagnose dvm group list` on the appliance to validate the grouping.

Example output is `Used: 2, Maximum: 3, Free: 1, Utilization: 66.67%`.
Free capacity cannot fall below zero. Utilization is used divided by maximum
as a percentage. In Setup, search for **FortiManager Device Groups** under Networking.
Choose **OK** (default), **WARN** or **CRIT** for full capacity and activate changes.
The selected state applies when usage reaches or exceeds the maximum. The service
returns to OK when capacity becomes available. Existing Checkmk notification rules
control delivery. A failed query, unknown group type or
invalid maximum produces UNKNOWN. The service retains available measurements
and omits calculated values when either input is unavailable.

### ADOM device counts

Each included ADOM has its own device summary and graphs. For example,

`FortiGates: 3, FortiAPs: 4, FortiSwitches: 1, FortiExtenders: 1, FortiSASE: 0`

The existing `devices` metric counts all DVMDB entries. The FortiGate count excludes
identified FortiSASE connectors. A connector reported by both the GUI and DVMDB
counts once. A disconnected connector still counts as present. If neither source
reports a connector, the FortiSASE count is zero.

FortiAP, FortiSwitch and FortiExtender counts use unique device identifiers from the
ADOM configuration. Unavailable access device lists also produce zero, so check
read permissions if a count is unexpectedly low. A failed ADOM device query
produces UNKNOWN. Appliance-wide license usage remains separate.

### FortiSASE Fabric Connector

Service discovery creates one service per included ADOM with a FortiSASE connector.
The service item is the ADOM name. The service evaluates `conn.status`,
`connection.conn` and `conn_status` when available. It interprets `up` or `1` as Up
and `down` or `2` as Down. Missing, conflicting or unrecognized states, an unavailable
connector and multiple connectors in the same ADOM produce UNKNOWN.
The SPA hub count stays in the inventory and has no effect on this service.

## Rules and defaults

| Rule | Default WARN / CRIT |
| --- | --- |
| FortiManager device license utilization | 80 / 90% |
| FortiManager resources: CPU | 80 / 90% |
| FortiManager resources: memory | 80 / 90% |
| FortiManager resources: disk | 80 / 90% |
| FortiManager support expiration | Below 30 / 14 days |

The collector reads `/gui/sys/license` through the GUI proxy. The
**FortiManager Device License** check maps its fields as follows:

| API field / calculation | Metric | Meaning |
| --- | --- | --- |
| `current_num_dev` | `used_devices` | Used device capacity |
| `max_num_dev` | `licensed_devices` | Licensed device capacity |
| `max_num_dev - current_num_dev` | `free_devices` | Remaining device capacity |
| `current_num_dev / max_num_dev * 100` | `utilization_percent` | Device license utilization |

For example, 8 used devices and a capacity of 10 produce 2 free devices and
80% utilization, reaching the default WARN threshold. Missing or invalid
capacity fields produce UNKNOWN. The check uses the appliance's capacity
fields directly; it does not calculate license usage by adding up ADOM device
counts or the individual managed-device types. Support status and expiry are
evaluated separately by **FortiManager Support**.

Exceeded license capacity and expired support always cause CRIT. Zero capacity
prevents percentage calculation: the result is CRIT with devices in use,
otherwise UNKNOWN. Negative free capacity during overuse is retained.

Support uses `licenses.FMWR`, falling back to `licenses.FCEM` if FMWR is absent.
Valid statuses are `valid`, `active`, `licensed` and `ok`, ignoring case.
`expired`, `invalid`, `unlicensed` and `disabled` cause CRIT. Other values are
UNKNOWN unless configured as valid after their meaning has been verified.

Expiry dates are extracted from `txt` in these formats: `YYYY-MM-DD`,
`YYYY/MM/DD`, `DD-Mon-YYYY` or `Mon DD, YYYY`. Unsupported dates produce UNKNOWN.
Remaining days use the Checkmk server's UTC calendar date.

## Metric units

Device and ADOM metrics are counts. Support lifetime is measured in days.

The **FortiManager resources** rule defines the unit of `memory_used` and
`memory_total`: **KiB** by default, with bytes or MiB as alternatives. Verify
that assumption against the firmware or GUI. Exported memory metrics are always
bytes. CPU, disk and memory percentages come from the corresponding API fields.

## Graphs

Graphs cover license counts and utilization, ADOM device counts, managed-device
types, resources and memory.

## Perf-O-Meters

Service views include Perf-O-Meters for system resources, support lifetime, licensing, device group utilization, managed device counts and network traffic.
Checkmk selects a matching display from the metrics reported by each service.
The focus range controls the scale and does not change alert thresholds.
Traffic displays show incoming traffic on the left and outgoing traffic on the right.
The stacked resource display places CPU above memory. Individual resource metrics also have single bars.

## Troubleshooting

If a device-count service is missing, verify ADOM access and exclusions. A valid empty list produces zero devices. A failed query produces UNKNOWN.

When upgrading from a build with **FortiManager System**, rescan the host and replace
that service with **FortiManager System Summary**. Remove obsolete discovered
`fortinet/hostname` and `fortinet/serial_number` labels and activate changes.
