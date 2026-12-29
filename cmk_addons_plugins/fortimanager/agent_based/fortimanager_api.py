"""
FortiManager: JSON section parser and API collection status check.
"""

import re
import json

from cmk.agent_based.v2 import AgentSection, HostLabel, CheckPlugin, Result, State

from ..lib.common import discover_single


def parse_fortimanager(string_table):
    """
    Parse the JSON agent payload for FortiManager.

    Input:
        string_table: Checkmk section rows containing the JSON agent payload.

    Output:
        Parsed section data, or an API error section when the JSON payload is invalid.

    """
    try:
        data = json.loads(''.join(row[0] for row in string_table if row))
        if isinstance(data, dict):
            return data
    except (ValueError, TypeError):
        pass
    return {'api': {'errors': ['Invalid FortiManager agent data']}}


def host_labels_fortimanager(section):
    """
    Identify FortiManager hosts using normalized model and system data.

    Input:
        section: Parsed fortimanager agent section.

    Output:
        Yields vendor, product and available model, deployment, HA mode and version labels.

    """
    yield HostLabel("cmk/vendor", "fortinet")
    yield HostLabel("fortinet/product", "fortimanager")
    system = section.get("system")
    data = system.get("data") if isinstance(system, dict) else None
    if not isinstance(data, dict):
        return
    model = data.get("Platform Type")
    if isinstance(model, str):
        model = model.strip().upper()
        platform = re.sub(r"^(?:FORTIMANAGER|FMG|FAZ)[ -]?", "", model)
        if platform and platform != "UNKNOWN":
            if "VM" in platform:
                yield HostLabel("fortinet/model", "FMG-VM")
                yield HostLabel("fortinet/deployment", "virtual")
            else:
                yield HostLabel("fortinet/model", "FMG-" + platform)
                if platform[0].isdigit() or model.startswith(("FAZ-", "FMG-")):
                    yield HostLabel("fortinet/deployment", "hardware")
    version = data.get("Version")
    mode = data.get("HA Mode")
    modes = {"standalone": "standalone", "stand-alone": "standalone", "a-p": "active-passive",
             "primary": "active-passive", "secondary": "active-passive", "a-a": "active-active",
             "active-passive": "active-passive", "active-active": "active-active"}
    normalized = "-".join(str(mode).lower().split())
    if normalized in modes:
        yield HostLabel("fortinet/ha_mode", modes[normalized])
    match = re.match(r"[vV]?(\d+(?:\.\d+){1,2})", version.strip()) if isinstance(version, str) else None
    if match:
        yield HostLabel("fortinet/version", match.group(1))


agent_section_fortimanager = AgentSection(
    name='fortimanager', parse_function=parse_fortimanager,
    host_label_function=host_labels_fortimanager,
)


def check_api(section):
    """
    Report collection failures and warn separately about unavailable interface data.

    Input:
        section: Parsed agent data for the registered section.

    Output:
        Yields Checkmk Result objects with monitoring states and diagnostic details.

    """
    api = section.get('api')
    if not isinstance(api, dict) or not isinstance(api.get('errors'), list):
        yield Result(state=State.UNKNOWN, summary='Missing API collection status')
    elif api['errors']:
        yield Result(state=State.CRIT, summary='; '.join(str(e) for e in api['errors']))
    elif section.get('interfaces', {}).get('errors'):
        yield Result(state=State.WARN, summary='Interface queries: ' + ', '.join(section['interfaces']['errors']))
    elif api.get('authentication') == 'token':
        yield Result(state=State.OK, summary='All API queries successful; API token, GUI queries disabled')
    else:
        yield Result(state=State.OK, summary='All API queries successful; session closed')


check_plugin_fortimanager_api = CheckPlugin(
    name='fortimanager_api', sections=['fortimanager'], service_name='FortiManager API',
    discovery_function=discover_single, check_function=check_api)
