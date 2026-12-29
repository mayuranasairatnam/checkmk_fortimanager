"""
Metric definitions and historical graphs.
"""
from cmk.graphing.v1 import Title
from cmk.graphing.v1.metrics import AutoPrecision, Color, DecimalNotation, IECNotation, Metric, SINotation, StrictPrecision, Unit
from cmk.graphing.v1.graphs import Graph, MinimalRange
from cmk.graphing.v1.perfometers import Bidirectional, Closed, FocusRange, Open, Perfometer, Stacked

COUNT = Unit(DecimalNotation(''), StrictPrecision(0))
PERCENT = Unit(DecimalNotation('%'), AutoPrecision(1))
BYTES = Unit(IECNotation('B'), AutoPrecision(2))
DAYS = Unit(DecimalNotation('days'), StrictPrecision(0))

metric_used_devices = Metric(name='used_devices', title=Title('Used device licenses'), unit=COUNT, color=Color.BLUE)
metric_licensed_devices = Metric(name='licensed_devices', title=Title('Licensed devices'), unit=COUNT, color=Color.GREEN)
metric_free_devices = Metric(name='free_devices', title=Title('Free device licenses'), unit=COUNT, color=Color.CYAN)
metric_utilization_percent = Metric(name='utilization_percent', title=Title('Device license utilization'), unit=PERCENT, color=Color.PURPLE)
metric_devices = Metric(name='devices', title=Title('ADOM devices'), unit=COUNT, color=Color.BLUE)
metric_fmg_device_groups = Metric(name='fmg_device_groups', title=Title('Used device groups'), unit=COUNT, color=Color.BLUE)
metric_fmg_free_device_groups = Metric(name='fmg_free_device_groups', title=Title('Free device groups'), unit=COUNT, color=Color.CYAN)
metric_fmg_device_groups_utilization = Metric(name='fmg_device_groups_utilization',
    title=Title('Device group utilization'), unit=PERCENT, color=Color.PURPLE)
metric_fmg_max_device_groups = Metric(name='fmg_max_device_groups', title=Title('Maximum device groups'), unit=COUNT, color=Color.GREEN)
metric_fmg_fortigates = Metric(name='fmg_fortigates', title=Title('FortiGates'), unit=COUNT, color=Color.BLUE)
metric_fmg_fortiap = Metric(name='fmg_fortiap', title=Title('FortiAPs'), unit=COUNT, color=Color.GREEN)
metric_fmg_fortiswitch = Metric(name='fmg_fortiswitch', title=Title('FortiSwitches'), unit=COUNT, color=Color.CYAN)
metric_fmg_fortiextender = Metric(name='fmg_fortiextender', title=Title('FortiExtenders'), unit=COUNT, color=Color.PURPLE)
metric_fmg_fortisase = Metric(name='fmg_fortisase', title=Title('FortiSASE connectors'), unit=COUNT, color=Color.ORANGE)
metric_fmg_support_days = Metric(name='fmg_support_days', title=Title('Remaining support lifetime'), unit=DAYS, color=Color.ORANGE)
metric_fmg_cpu_percent = Metric(name='fmg_cpu_percent', title=Title('CPU average'), unit=PERCENT, color=Color.BLUE)
metric_fmg_disk_percent = Metric(name='fmg_disk_percent', title=Title('Disk usage'), unit=PERCENT, color=Color.GREEN)
metric_fmg_memory_percent = Metric(name='fmg_memory_percent', title=Title('Memory usage'), unit=PERCENT, color=Color.PURPLE)
metric_fmg_memory_used = Metric(name='fmg_memory_used', title=Title('Memory used'), unit=BYTES, color=Color.BLUE)
metric_fmg_memory_total = Metric(name='fmg_memory_total', title=Title('Memory total'), unit=BYTES, color=Color.GREEN)
metric_fmg_memory_free = Metric(name='fmg_memory_free', title=Title('Memory free'), unit=BYTES, color=Color.CYAN)

graph_fortimanager_license = Graph(name='fortimanager_license', title=Title('FortiManager device licenses'),
    simple_lines=['used_devices', 'licensed_devices', 'free_devices'])
graph_fortimanager_managed = Graph(name='fortimanager_managed', title=Title('FortiManager ADOM devices by type'),
    simple_lines=['fmg_fortigates', 'fmg_fortiap', 'fmg_fortiswitch', 'fmg_fortiextender', 'fmg_fortisase'],
    optional=['fmg_fortiextender', 'fmg_fortisase'])
graph_fortimanager_resources = Graph(name='fortimanager_resources', title=Title('FortiManager utilization'),
    simple_lines=['fmg_cpu_percent', 'fmg_memory_percent', 'fmg_disk_percent'])
graph_fortimanager_memory = Graph(name='fortimanager_memory', title=Title('FortiManager memory'),
    simple_lines=['fmg_memory_used', 'fmg_memory_total', 'fmg_memory_free'])
perfometer_fortimanager_license = Perfometer(name='fortimanager_license',
    focus_range=FocusRange(Closed(0), Closed(100)), segments=['utilization_percent'])

# Single-metric graphs also work when other API measurements are unavailable.
graph_fortimanager_license_utilization = Graph(name='fortimanager_license_utilization', title=Title('FortiManager Device license utilization'),
    simple_lines=['utilization_percent'], minimal_range=MinimalRange(0, 100))
graph_fortimanager_device_groups = Graph(name='fortimanager_device_groups', title=Title('FortiManager Device Groups'),
    simple_lines=['fmg_device_groups', 'fmg_max_device_groups', 'fmg_free_device_groups'],
    optional=['fmg_max_device_groups', 'fmg_free_device_groups'])
graph_fortimanager_free_device_groups = Graph(name='fortimanager_free_device_groups', title=Title('Free device groups'),
    simple_lines=['fmg_free_device_groups'], conflicting=['fmg_device_groups'])
graph_fortimanager_device_groups_utilization = Graph(name='fortimanager_device_groups_utilization',
    title=Title('FortiManager Device Group Utilization'), simple_lines=['fmg_device_groups_utilization'],
    minimal_range=MinimalRange(0, 100))
graph_fortimanager_max_device_groups = Graph(name='fortimanager_max_device_groups', title=Title('FortiManager Maximum device groups'),
    simple_lines=['fmg_max_device_groups'], conflicting=['fmg_device_groups'])
graph_fortimanager_adom_devices = Graph(name='fortimanager_adom_devices', title=Title('FortiManager ADOM devices'),
    simple_lines=['devices'], conflicting=['vdoms'])
graph_fortimanager_fortigates = Graph(name='fortimanager_fortigates', title=Title('FortiManager FortiGates'),
    simple_lines=['fmg_fortigates'])
graph_fortimanager_fortiap = Graph(name='fortimanager_fortiap', title=Title('FortiManager FortiAPs'),
    simple_lines=['fmg_fortiap'])
graph_fortimanager_fortiswitch = Graph(name='fortimanager_fortiswitch', title=Title('FortiManager FortiSwitches'),
    simple_lines=['fmg_fortiswitch'])
graph_fortimanager_fortiextender = Graph(name='fortimanager_fortiextender', title=Title('FortiManager FortiExtenders'),
    simple_lines=['fmg_fortiextender'])
graph_fortimanager_fortisase = Graph(name='fortimanager_fortisase', title=Title('FortiManager FortiSASE connectors'),
    simple_lines=['fmg_fortisase'])
graph_fortimanager_support = Graph(name='fortimanager_support', title=Title('FortiManager Remaining support lifetime'),
    simple_lines=['fmg_support_days'])
graph_fortimanager_cpu = Graph(name='fortimanager_cpu', title=Title('FortiManager CPU average'),
    simple_lines=['fmg_cpu_percent'], minimal_range=MinimalRange(0, 100))
graph_fortimanager_disk = Graph(name='fortimanager_disk', title=Title('FortiManager Disk usage'),
    simple_lines=['fmg_disk_percent'], minimal_range=MinimalRange(0, 100))
graph_fortimanager_memory_percent = Graph(name='fortimanager_memory_percent', title=Title('FortiManager Memory usage'),
    simple_lines=['fmg_memory_percent'], minimal_range=MinimalRange(0, 100))
graph_fortimanager_memory_used = Graph(name='fortimanager_memory_used', title=Title('FortiManager Memory used'),
    simple_lines=['fmg_memory_used'])
graph_fortimanager_memory_total = Graph(name='fortimanager_memory_total', title=Title('FortiManager Memory total'),
    simple_lines=['fmg_memory_total'])
graph_fortimanager_memory_free = Graph(name='fortimanager_memory_free', title=Title('FortiManager Memory free'),
    simple_lines=['fmg_memory_free'])

metric_fmg_if_in_bps = Metric(name='fmg_if_in_bps', title=Title('Interface traffic (In)'),
    unit=Unit(SINotation('bit/s'), AutoPrecision(2)), color=Color.BLUE)

metric_fmg_if_out_bps = Metric(name='fmg_if_out_bps', title=Title('Interface traffic (Out)'),
    unit=Unit(SINotation('bit/s'), AutoPrecision(2)), color=Color.GREEN)
graph_fortimanager_interface_bps = Graph(name='fortimanager_interface_bps', title=Title('Interface traffic'),
    simple_lines=['fmg_if_in_bps', 'fmg_if_out_bps'], optional=['fmg_if_out_bps'])
graph_fortimanager_interface_bps_out = Graph(name='fortimanager_interface_bps_out', title=Title('Interface traffic (Out)'),
    simple_lines=['fmg_if_out_bps'], conflicting=['fmg_if_in_bps'])

metric_fmg_if_in_usage = Metric(name='fmg_if_in_usage', title=Title('Interface utilization (In)'),
    unit=Unit(DecimalNotation('%'), AutoPrecision(2)), color=Color.BLUE)

metric_fmg_if_out_usage = Metric(name='fmg_if_out_usage', title=Title('Interface utilization (Out)'),
    unit=Unit(DecimalNotation('%'), AutoPrecision(2)), color=Color.GREEN)
graph_fortimanager_interface_usage = Graph(name='fortimanager_interface_usage', title=Title('Interface utilization'),
    simple_lines=['fmg_if_in_usage', 'fmg_if_out_usage'], optional=['fmg_if_out_usage'])
graph_fortimanager_interface_usage_out = Graph(name='fortimanager_interface_usage_out', title=Title('Interface utilization (Out)'),
    simple_lines=['fmg_if_out_usage'], conflicting=['fmg_if_in_usage'])

metric_fmg_if_rx_packets = Metric(name='fmg_if_rx_packets', title=Title('Interface packet rate (In)'),
    unit=Unit(DecimalNotation('/s'), AutoPrecision(2)), color=Color.BLUE)

metric_fmg_if_tx_packets = Metric(name='fmg_if_tx_packets', title=Title('Interface packet rate (Out)'),
    unit=Unit(DecimalNotation('/s'), AutoPrecision(2)), color=Color.GREEN)
graph_fortimanager_interface_packets = Graph(name='fortimanager_interface_packets', title=Title('Interface packet rate'),
    simple_lines=['fmg_if_rx_packets', 'fmg_if_tx_packets'], optional=['fmg_if_tx_packets'])
graph_fortimanager_interface_packets_out = Graph(name='fortimanager_interface_packets_out', title=Title('Interface packet rate (Out)'),
    simple_lines=['fmg_if_tx_packets'], conflicting=['fmg_if_rx_packets'])

perfometer_fmg_resources = Stacked(
    name="fmg_resources",
    upper=Perfometer(name="fmg_resources_cpu", focus_range=FocusRange(Closed(0), Closed(100)),
                     segments=["fmg_cpu_percent"]),
    lower=Perfometer(name="fmg_resources_memory", focus_range=FocusRange(Closed(0), Closed(100)),
                     segments=["fmg_memory_percent"]),
)
perfometer_fmg_cpu_percent = Perfometer(
    name="fmg_cpu_percent", focus_range=FocusRange(Closed(0), Closed(100)), segments=["fmg_cpu_percent"],
)
perfometer_fmg_memory_percent = Perfometer(
    name="fmg_memory_percent", focus_range=FocusRange(Closed(0), Closed(100)), segments=["fmg_memory_percent"],
)
perfometer_fmg_disk_percent = Perfometer(
    name="fmg_disk_percent", focus_range=FocusRange(Closed(0), Closed(100)), segments=["fmg_disk_percent"],
)
perfometer_fmg_support_days = Perfometer(
    name="fmg_support_days", focus_range=FocusRange(Open(0), Open(365)), segments=["fmg_support_days"],
)
perfometer_fmg_if_in_usage_pair = Bidirectional(
    name="fmg_if_in_usage_pair",
    left=Perfometer(name="fmg_if_in_usage_pair_left", focus_range=FocusRange(Closed(0), Closed(100)),
                    segments=["fmg_if_in_usage"]),
    right=Perfometer(name="fmg_if_in_usage_pair_right", focus_range=FocusRange(Closed(0), Closed(100)),
                     segments=["fmg_if_out_usage"]),
)
perfometer_fmg_if_in_bps_pair = Bidirectional(
    name="fmg_if_in_bps_pair",
    left=Perfometer(name="fmg_if_in_bps_pair_left", focus_range=FocusRange(Closed(0), Open(1000000)),
                    segments=["fmg_if_in_bps"]),
    right=Perfometer(name="fmg_if_in_bps_pair_right", focus_range=FocusRange(Closed(0), Open(1000000)),
                     segments=["fmg_if_out_bps"]),
)
perfometer_fmg_device_groups_utilization = Perfometer(
    name="fmg_device_groups_utilization", focus_range=FocusRange(Closed(0), Closed(100)), segments=["fmg_device_groups_utilization"],
)
perfometer_fmg_fortigates = Perfometer(
    name="fmg_fortigates", focus_range=FocusRange(Closed(0), Open(100)), segments=["fmg_fortigates"],
)
perfometer_fmg_fortiap = Perfometer(
    name="fmg_fortiap", focus_range=FocusRange(Closed(0), Open(100)), segments=["fmg_fortiap"],
)
perfometer_fmg_fortiswitch = Perfometer(
    name="fmg_fortiswitch", focus_range=FocusRange(Closed(0), Open(100)), segments=["fmg_fortiswitch"],
)
perfometer_fmg_fortiextender = Perfometer(
    name="fmg_fortiextender", focus_range=FocusRange(Closed(0), Open(100)), segments=["fmg_fortiextender"],
)
perfometer_fmg_fortisase = Perfometer(
    name="fmg_fortisase", focus_range=FocusRange(Closed(0), Open(100)), segments=["fmg_fortisase"],
)
perfometer_fmg_memory_used = Perfometer(
    name="fmg_memory_used", focus_range=FocusRange(Closed(0), Open(1073741824)), segments=["fmg_memory_used"],
)
perfometer_fmg_memory_free = Perfometer(
    name="fmg_memory_free", focus_range=FocusRange(Closed(0), Open(1073741824)), segments=["fmg_memory_free"],
)
perfometer_fmg_memory_total = Perfometer(
    name="fmg_memory_total", focus_range=FocusRange(Closed(0), Open(1073741824)), segments=["fmg_memory_total"],
)
