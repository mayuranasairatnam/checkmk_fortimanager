"""
FortiManager: ADOM discovery and monitoring checks.
"""

from cmk.agent_based.v2 import CheckPlugin, Metric, Result, Service, State

from ..lib.common import count, source


def discover_adoms(section):
    """
    Discover services for ADOMs.

    Input:
        section: Parsed agent data for the registered section.

    Output:
        Yields Checkmk Service objects according to the discovery conditions.

    """
    data, error = source(section, 'adoms')
    if not error:
        for name in sorted(data):
            yield Service(item=name)


def check_adoms(item, section):
    """
    Report device counts for one ADOM, keeping FortiSASE connectors separate.

    Input:
        item: Service item identifying the monitored entity.
        section: Parsed agent data for the registered section.

    Output:
        Yields an error or an OK result, the original DVMDB count and five counts by type.

    """
    data, error = source(section, 'adoms')
    if error:
        yield Result(state=State.UNKNOWN, summary=error)
        return
    entry = data.get(item)
    if not isinstance(entry, dict):
        yield Result(state=State.UNKNOWN, summary='ADOM no longer returned by API; run service discovery')
        return
    if entry.get('error'):
        yield Result(state=State.UNKNOWN, summary=str(entry['error']))
        return
    value = count(entry.get('count'))
    if value is None:
        yield Result(state=State.UNKNOWN, summary='Missing or invalid ADOM device count')
        return
    inventory = section.get('inventory', {}).get(item, {})
    access = inventory.get('access', {})
    gates = inventory.get('devices')
    counts = [('FortiGates', 'fmg_fortigates', len(gates) if isinstance(gates, list) else value)]
    for label, kind, identifier in (('FortiAPs', 'fortiap', 'wtp-id'),
                                    ('FortiSwitches', 'fortiswitch', 'switch-id'),
                                    ('FortiExtenders', 'fortiextender', 'id')):
        records = access.get(kind)
        identities = set()
        if isinstance(records, list):
            for record in records:
                identity = record.get('sn') or record.get('serial') or record.get(identifier) or record.get('name')
                if identity:
                    identities.add(str(identity))
        counts.append((label, 'fmg_' + kind, len(identities)))
    counts.append(('FortiSASE', 'fmg_fortisase', len(inventory.get('sase_connections', {}))))
    summary = ', '.join(f'{label}: {number:.0f}' for label, _, number in counts)
    yield Result(state=State.OK, summary=summary, details=summary)
    yield Metric('devices', value)
    for _, name, number in counts:
        yield Metric(name, number)


check_plugin_fortimanager_adoms = CheckPlugin(
    name='fortimanager_adoms', sections=['fortimanager'], service_name='FortiManager ADOM %s Devices',
    discovery_function=discover_adoms, check_function=check_adoms)


def discover_sase(section):
    """
    Discover one FortiSASE Fabric Connector service per ADOM with a connector.

    Input:
        section: Parsed FortiManager agent data.

    Output:
        Yields a Checkmk service keyed by ADOM name for each matching ADOM.

    """
    for adom, data in sorted(section.get('inventory', {}).items()):
        if data.get('sase_connections'):
            yield Service(item=adom)


def check_sase(item, section):
    """
    Evaluate the FortiSASE management connection for one ADOM.

    Input:
        item: ADOM name.
        section: Parsed FortiManager agent data.

    Output:
        Yields OK for up, CRIT for down or UNKNOWN for unavailable or ambiguous data.

    """
    data = section.get('inventory', {}).get(item, {})
    connections = data.get('sase_connections', {})
    if not connections:
        error = data.get('status_errors', {}).get('fortisase')
        yield Result(state=State.UNKNOWN, summary=error or 'FortiSASE connector unavailable')
    elif len(connections) > 1:
        yield Result(state=State.UNKNOWN, summary='Multiple FortiSASE connectors in this ADOM')
    else:
        status = next(iter(connections.values()))
        if status == 'up':
            yield Result(state=State.OK, summary='Connection: Up')
        elif status == 'down':
            yield Result(state=State.CRIT, summary='Connection: Down')
        else:
            yield Result(state=State.UNKNOWN, summary='Connection status unavailable or inconsistent')


check_plugin_fortimanager_sase = CheckPlugin(
    name='fortimanager_sase', sections=['fortimanager'], service_name='FortiManager FortiSASE Fabric Connector %s',
    discovery_function=discover_sase, check_function=check_sase)
