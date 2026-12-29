"""
FortiManager: hardware and software inventory.
"""
from cmk.agent_based.v2 import Attributes, InventoryPlugin, TableRow


def fields(device, serial_key='sn'):
    """
    Extract supported inventory fields from a device record.

    Input:
        device: Device data returned by the FortiManager API.
        serial_key: API field containing the device serial number.

    Output:
        Dictionary of available inventory fields with text values.

    """
    result = {}
    for dest, source in (('name', 'name'), ('hostname', 'hostname'), ('serial_number', serial_key),
                         ('ip_address', 'ip'), ('model', 'platform_str'), ('build', 'build')):
        value = device.get(source)
        if value is not None and value != '':
            result[dest] = str(value)
    os_ver, mr, patch = (device.get(k) for k in ('os_ver', 'mr', 'patch'))
    if isinstance(os_ver, str) and '.' in os_ver and isinstance(patch, int) and patch >= 0:
        result['version'] = f'{os_ver}.{patch}'
    elif isinstance(os_ver, int) and isinstance(mr, int) and isinstance(patch, int) and min(os_ver, mr, patch) >= 0:
        result['version'] = f'{os_ver}.{mr}.{patch}'
    elif isinstance(device.get('version'), str):
        result['version'] = device['version']
    return result


def inventory_fortimanager(section):
    """
    Add FortiManager devices to the hardware and software inventory.

    Input:
        section: Parsed FortiManager agent data, including inventory records.

    Output:
        Yields FortiSASE connector attributes per ADOM and device attributes and tables by parent.

    """
    inventory = section.get('inventory', {})
    if not isinstance(inventory, dict):
        return
    for adom, data in inventory.items():
        if not isinstance(data, dict):
            continue
        base = ['software', 'applications', 'fortimanager', str(adom)]
        for connector, values in data.get('fortisase', {}).items():
            yield Attributes(path=base + ['FortiSASE', connector], inventory_attributes=values)
        for device in data.get('devices', []):
            name = device.get('name')
            if not name:
                continue
            path = base + [name]
            values = fields(device)
            values.pop('hostname', None)
            yield Attributes(path=path, inventory_attributes=values)
            for member in device.get('members', []):
                serial = member.get('sn')
                if serial:
                    yield TableRow(path=path + ['cluster_members'], key_columns={'serial_number': serial},
                                   inventory_columns={k: v for k, v in member.items() if k != 'sn'})
        for kind, entries in data.get('access', {}).items():
            if not isinstance(entries, list):
                continue
            serial_key = {'fortiap': 'wtp-id', 'fortiswitch': 'switch-id', 'fortiextender': 'id'}.get(kind)
            if not serial_key:
                continue
            for entry in entries:
                serial = entry.get('sn') or entry.get('serial')
                if not serial and kind in ('fortiap', 'fortiextender'):
                    serial = entry.get(serial_key)
                identity = entry.get(serial_key) or serial
                if not identity:
                    continue
                values = fields(entry, serial_key)
                row_name = values.pop('name', None) or str(identity)
                if kind == 'fortiextender':
                    row_name = entry.get('ext-name') or row_name
                if serial:
                    values['serial_number'] = str(serial)
                else:
                    values.pop('serial_number', None)
                if 'platform' in entry:
                    values['model'] = str(entry['platform'])
                model = values.get('model')
                if kind == 'fortiap' and model and not model.casefold().startswith('fortiap-'):
                    if model.startswith('FP') and model[2:3].isdigit():
                        model = model[2:]
                    values['model'] = f'FortiAP-{model}'
                if kind == 'fortiextender':
                    # Fortinet's FXE11F hardware code identifies the FEX-101F-EA.
                    if str(serial).startswith('FXE11F') and model in (None, 'E11F', 'FortiExtender-E11F'):
                        values['model'] = 'FortiExtender-101F-EA'
                    values = {key: values[key] for key in ('ip_address', 'model', 'serial_number', 'version')
                              if key in values}
                for parent in set(entry.get('parents') or ['unassigned']):
                    yield TableRow(path=base + [parent, kind], key_columns={'name': row_name},
                                   inventory_columns=values)


inventory_plugin_fortimanager = InventoryPlugin(
    name='fortimanager_inventory', sections=['fortimanager'], inventory_function=inventory_fortimanager)
