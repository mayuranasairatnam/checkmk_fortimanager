"""
FortiManager: System identity and capacity checks.
"""

from cmk.agent_based.v2 import CheckPlugin, Metric, Result, Service, State

from ..lib.common import count, discover_single, source


SYSTEM_FIELDS = ('Version',)


def discover_system(section):
    """
    Discover services for system.

    Input:
        section: Parsed agent data for the registered section.

    Output:
        Yields Checkmk Service objects according to the discovery conditions.

    """
    for field in SYSTEM_FIELDS:
        yield Service(item=field)


def check_system(item, section):
    """
    Report a system identity field.

    Input:
        item: Service item identifying the monitored entity.
        section: Parsed agent data for the registered section.

    Output:
        Yields a result with the field value or an error.

    """
    if item not in SYSTEM_FIELDS:
        yield Result(state=State.UNKNOWN, summary='System service replaced by dedicated sensors; run service discovery')
        return
    data, error = source(section, 'system')
    if error:
        yield Result(state=State.UNKNOWN, summary=error)
        return
    value = data.get(item)
    if value is None or value == '':
        yield Result(state=State.UNKNOWN, summary='Missing field: ' + item)
        return
    yield Result(state=State.OK, summary=str(value))


check_plugin_fortimanager_system = CheckPlugin(
    name='fortimanager_system', sections=['fortimanager'], service_name='FortiManager System %s',
    discovery_function=discover_system, check_function=check_system)


def check_device_groups(params, section):
    """
    Report device group usage across all visible ADOMs against the system maximum.

    Input:
        params: Check parameters selecting the service state at full capacity.
        section: Parsed FortiManager system and device group data.

    Output:
        Yields the configured state at or above capacity, OK below it or UNKNOWN for missing data.
        Also yields the available usage and capacity metrics.

    """
    system, system_error = source(section, 'system')
    groups, group_error = source(section, 'device_groups')
    maximum = count(system.get('Max Number of Device Groups')) if not system_error else None
    used = count(groups.get('used')) if not group_error else None
    if used is None or not maximum:
        error = group_error or system_error or 'Missing or invalid device group usage or maximum'
        yield Result(state=State.UNKNOWN, summary=error)
    else:
        free = max(0, maximum - used)
        utilization = 100 * used / maximum
        state = State.OK
        if used >= maximum:
            state = {'ok': State.OK, 'warn': State.WARN, 'crit': State.CRIT}.get(params.get('full_state', 'ok'), State.UNKNOWN)
        yield Result(state=state, summary=(
            f'Used: {used:.0f}, Maximum: {maximum:.0f}, Free: {free:.0f}, Utilization: {utilization:.2f}%'))
        yield Metric('fmg_free_device_groups', free)
        yield Metric('fmg_device_groups_utilization', utilization)
    if maximum is not None:
        yield Metric('fmg_max_device_groups', maximum)
    if used is not None:
        yield Metric('fmg_device_groups', used)


check_plugin_fortimanager_device_groups = CheckPlugin(
    name='fortimanager_device_groups', sections=['fortimanager'], service_name='FortiManager Device Groups',
    discovery_function=discover_single, check_function=check_device_groups,
    check_ruleset_name='fortimanager_device_groups', check_default_parameters={'full_state': 'ok'})


def check_system_info(section):
    """
    Label the hostname and platform model and show local and HA peer serials in the summary and details.

    Input:
        section: Parsed FortiManager agent data containing the system status.

    Output:
        Yields a system result with available serials. Missing system status produces UNKNOWN.

    """
    data, error = source(section, 'system')
    if error:
        yield Result(state=State.UNKNOWN, summary=error)
        return
    values = []
    for field in ('Hostname', 'Platform Type', 'Serial Number', 'HA Mode'):
        value = data.get(field)
        values.append(value.strip() if isinstance(value, str) and value.strip() else 'unavailable')
    hostname, platform, serial, mode = values
    if all(value == 'unavailable' for value in values):
        yield Result(state=State.UNKNOWN, summary='System information unavailable')
        return
    details = f'Hostname: {hostname}\nPlatform Model: {platform}\nSerial Number: {serial}\nHA Mode: {mode}'
    summary = f'Hostname: {hostname}, Platform Model: {platform}, SN: {serial}, HA: {mode}'
    if 'ha_peer_serials' in data:
        peers = ', '.join(data['ha_peer_serials']) or 'unavailable'
        if data['ha_peer_serials']:
            summary += f', HA SN: {peers}'
        details += f'\nHA peer serial numbers: {peers}'
    yield Result(state=State.OK, summary=summary, details=details)


check_plugin_fortimanager_system_info = CheckPlugin(
    name='fortimanager_system_info', sections=['fortimanager'], service_name='FortiManager System Summary',
    discovery_function=discover_single, check_function=check_system_info)
