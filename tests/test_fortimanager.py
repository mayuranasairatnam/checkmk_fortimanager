"""
Offline regression tests. Small API doubles are used when Checkmk is absent.

Transport, collector and check behavior are tested; doubles do not prove that
Checkmk can load the package. Run discovery on the target site as documented.

Input:
    The plug-in sources and simulated dependencies used by the test cases.

Output:
    Offline test cases available to unittest discovery and direct execution.
"""
import ast
import copy
from datetime import datetime, timedelta, timezone
from enum import IntEnum
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT / 'cmk_addons_plugins' / 'fortimanager'
AGENT = FAMILY / 'libexec' / 'agent_fortimanager'


def load(name, path):
    """
    Load a Python module or extensionless special agent from its source path.

    Input:
        A module name and path to a Python source file or agent executable.

    Output:
        The loaded module.
    """
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


try:
    importlib.import_module('cmk.agent_based.v2')
except ImportError:
    class State(IntEnum):
        """
        Offline stand-in for Checkmk monitoring states.

        Input:
            Constructor arguments supported by the base class.

        Output:
            State instance.
        """
        OK = 0
        WARN = 1
        CRIT = 2
        UNKNOWN = 3

    class Record:
        """
        Attribute container used by the offline Checkmk API doubles.

        Input:
            **kwargs: Attributes stored on the record.

        Output:
            Record instance.
        """
        def __init__(self, **kwargs):
            """
            Initialize the Record instance.

            Input:
                kwargs: Attribute names and values stored on the test double.

            Output:
                None; initializes instance attributes for subsequent operations.
            """
            self.__dict__.update(kwargs)

    class Metric(Record):
        """
        Offline Checkmk metric record containing a name and value.

        Input:
            name: Name assigned to the object being created.
            value: Raw value to validate or convert.
            **kwargs: Attributes stored on the record.

        Output:
            Metric instance.
        """
        def __init__(self, name, value, **kwargs):
            """
            Initialize the Metric instance.

            Input:
                name: Name assigned to the object being created.
                value: Raw value to validate or convert.
                kwargs: Attribute names and values stored on the test double.

            Output:
                None; initializes instance attributes for subsequent operations.
            """
            super().__init__(name=name, value=value, **kwargs)

    class Result(Record):
        """
        Offline Checkmk result record containing state and output text.

        Input:
            Constructor arguments supported by the base class.

        Output:
            Result instance.
        """
        pass

    def check_levels(value, levels_upper=None, levels_lower=None, metric_name=None, label='', render_func=str, **kwargs):
        """
        Apply fixed warning and critical levels in the offline API double.

        Input:
            value: Raw value to validate or convert.
            levels_upper: Upper warning and critical levels in Checkmk format.
            levels_lower: Lower warning and critical levels in Checkmk format.
            metric_name: Metric name, or None to omit the metric.
            label: Human-readable label for the output.
            render_func: Callable formatting the measured value for the summary.
            kwargs: Additional keyword arguments forwarded to the operation.

        Output:
            Yields a Result and, when requested, a Metric for the supplied value.
        """
        state = State.OK
        for levels, lower in ((levels_upper, False), (levels_lower, True)):
            if levels and levels[0] == 'fixed':
                warn, crit = levels[1]
                if (value < crit if lower else value >= crit):
                    state = max(state, State.CRIT)
                elif (value < warn if lower else value >= warn):
                    state = max(state, State.WARN)
        yield Result(state=state, summary=f'{label}: {render_func(value)}')
        if metric_name:
            yield Metric(metric_name, value)

    api = types.ModuleType('cmk.agent_based.v2')
    for name, value in {'HostLabel': tuple, 'AgentSection': Record, 'CheckPlugin': Record, 'InventoryPlugin': Record,
                        'Attributes': Record, 'TableRow': Record, 'Metric': Metric,
                        'Result': Result, 'Service': Record, 'State': State,
                        'check_levels': check_levels, 'render': types.SimpleNamespace(
                            percent=lambda v: f'{v:.1f}%', bytes=lambda v: f'{v} B')}.items():
        setattr(api, name, value)
    api.GetRateError = ValueError
    api.get_rate = None
    api.get_value_store = dict
    api.render.networkbandwidth = str
    for name in ('cmk', 'cmk.agent_based'):
        sys.modules[name] = types.ModuleType(name)
    sys.modules['cmk.agent_based.v2'] = api

agent = load('fmg_agent', AGENT)
check_types = importlib.import_module('cmk.agent_based.v2')

# Resolve the plugin namespace through the same import link used during development.
sys.path.insert(0, str(ROOT))
from cmk_addons.plugins.fortimanager.lib import common  # noqa: E402 - Install Checkmk API doubles first.
from cmk_addons.plugins.fortimanager.agent_based import (  # noqa: E402 - Install Checkmk API doubles first.
    fortimanager as legacy_checks,
    fortimanager_inventory as inventory_checks,
    fortimanager_api as api_checks,
    fortimanager_interfaces as interface_checks,
    fortimanager_system as system_checks,
    fortimanager_license as license_checks,
    fortimanager_adoms as adoms_checks,
    fortimanager_support as support_checks,
    fortimanager_resources as resources_checks,
)

CHECK_MODULES = (
    legacy_checks,
    interface_checks,
    api_checks,
    system_checks,
    license_checks,
    adoms_checks,
    support_checks,
    resources_checks,
)


LICENSE = {'current_num_dev': 8, 'max_num_dev': 10,
           'dev_num_count': {k: {'val': v} for k, v in (
               ('fgt_cnt', 8), ('fap_cnt', 0), ('fsw_cnt', 2), ('fex_cnt', 0))},
           'licenses': {'FMWR': {'status': 'Valid', 'txt': 'Expires on 2099-01-01'}}}
RESOURCES = {'cpu_avg': 12, 'disk': 20, 'memory': 50, 'memory_used': 512, 'memory_total': 1024}
SYSTEM = {key: ('0' if key == 'HA Mode' else 'value') for key in agent.SYSTEM_KEYS}
SYSTEM.update({'Max Number of Admin Domains': 2, 'Max Number of Device Groups': 3})

# Sanitized FortiManager 7.6 GUI response: FCEM support, no fex_cnt.
LICENSE_76 = {
    'current_num_dev': 3, 'max_num_dev': 3,
    'dev_num_count': {'fap_cnt': {'label': 'FortiAPs', 'val': 4},
                      'fgt_cnt': {'label': 'FortiGates/Logging Devices', 'val': 3},
                      'fsw_cnt': {'label': 'FortiSwitches', 'val': 1}},
    'licenses': {'FCEM': {'css': 'ok', 'status': 'ok',
                          'txt': 'Web/Online Support (Expires 2028-06-14)'}},
}


class FakeClient:
    """
    Fixture API client supporting deterministic responses and failures.

    Input:
        failures: Fixture overrides used to simulate API failures.

    Output:
        FakeClient instance.
    """
    def __init__(self, failures=None):
        """
        Initialize the FakeClient instance.

        Input:
            failures: Fixture overrides used to simulate API failures.

        Output:
            None; initializes instance attributes for subsequent operations.
        """
        self.failures = failures or {}
        self.calls = []
        self.logged_out = False

    def login(self, user, password):
        """
        Record or simulate authentication in the fixture client.

        Input:
            user: Account name used for authentication.
            password: Password used for authentication.

        Output:
            None; updates fixture authentication state or raises the configured error.
        """
        self.calls.append('login')
        if 'login' in self.failures:
            raise agent.APIError(self.failures['login'])

    def logout(self):
        """
        Record or simulate session cleanup in the fixture client.

        Input:
            Current instance state.

        Output:
            None; updates fixture logout state or raises the configured error.
        """
        self.logged_out = True
        if 'logout' in self.failures:
            raise agent.APIError(self.failures['logout'])

    def call(self, url, **kwargs):
        """
        Return a fixture response or simulate a configured API failure.

        Input:
            url: Requested API path.
            kwargs: Request options including verbose enumeration and GUI flags.

        Output:
            Fixture response with empty device groups by default, or a simulated API error.

        """
        self.calls.append((url, kwargs))
        if url in self.failures:
            failure = self.failures[url]
            if isinstance(failure, str):
                raise agent.APIError(failure)
            return failure
        if url.startswith('/pm/config/adom/') or url.endswith('/group'):
            return []
        return copy.deepcopy({
            '/cli/global/system/interface': [], '/gui/sys/faceplate': [],
            '/sys/status': SYSTEM, '/gui/sys/license': LICENSE,
            '/gui/sys/resource/realtime': RESOURCES,
            '/gui/device/platforms': [],
            '/dvmdb/adom': [{'name': 'empty'}, {'name': 'production / 7.4'}],
            '/dvmdb/adom/empty/device': [],
            '/dvmdb/adom/production%20%2F%207.4/device': [{'name': 'fgt1'}],
        }[url])


def section(client=None):
    """
    Build parsed section data from the fixture API client.

    Input:
        client: Client used to obtain API or SSH data.

    Output:
        Collected section mapping for use by the check tests.
    """
    return agent.collect(client or FakeClient(), 'test-user', 'test-password')


def metrics(results):
    """
    Index emitted metrics by their names.

    Input:
        results: Check results or collected section records to process.

    Output:
        Mapping of metric names to their measured values.
    """
    return {r.name: r.value for r in results if isinstance(r, check_types.Metric)}


def states(results):
    """
    Extract monitoring states from emitted results.

    Input:
        results: Check results or collected section records to process.

    Output:
        List of states from Result objects.
    """
    return [r.state for r in results if isinstance(r, check_types.Result)]


class CollectorTests(unittest.TestCase):
    """
    Regression tests for Collector.

    Input:
        Test method selected by the unittest runner.

    Output:
        CollectorTests instance.
    """
    def test_excluded_adoms_are_not_queried_or_discovered(self):
        """
        Exclude selected ADOMs without hiding failures in the remaining scope.

        Input:
            Fixture ADOMs with an excluded failing endpoint and retained root/test ADOMs.

        Output:
            None; assertions verify query scope, discovery and explicit exclusion metadata.
        """
        overrides = {
            '/dvmdb/adom': [{'name': 'FortiWeb'}, {'name': 'root'}, {'name': 'test'}],
            '/dvmdb/adom/FortiWeb/device': 'must not be queried',
            '/dvmdb/adom/root/device': [{'name': 'firewall'}],
            '/dvmdb/adom/test/device': [],
        }
        client = FakeClient(overrides)
        data = agent.collect(client, 'test-user', 'test-password', ('FortiWeb', 'others'))
        self.assertEqual(data['adoms']['excluded'], ['FortiWeb'])
        self.assertEqual([service.item for service in adoms_checks.discover_adoms(data)], ['root', 'test'])
        self.assertEqual(data['api']['errors'], [])
        self.assertFalse(any(isinstance(call, tuple) and call[0] == '/dvmdb/adom/FortiWeb/device'
                             for call in client.calls))
        failed = agent.collect(FakeClient(dict(overrides, **{'/dvmdb/adom/root/device': 'timeout'})),
                               'test-user', 'test-password', ('FortiWeb',))
        self.assertEqual(failed['adoms']['data']['root']['error'], 'timeout')
        self.assertTrue(failed['api']['errors'])
        empty = agent.collect(FakeClient(overrides), 'test-user', 'test-password',
                              ('FortiWeb', 'root', 'test'))
        self.assertEqual(empty['adoms']['data'], {})
        self.assertEqual(empty['api']['errors'], [])
        self.assertEqual(list(adoms_checks.discover_adoms(empty)), [])

    def test_cli_passes_adom_exclusions_to_collector(self):
        """
        Forward repeated exclusion options from the standalone agent CLI.

        Input:
            Command-line exclusions and a mocked collector.

        Output:
            None; assertions verify exact exclusion names reach the collector.
        """
        with patch.object(agent, 'Client', return_value=FakeClient()), \
                patch.object(agent, 'collect', return_value={}) as collect, \
                patch.object(agent.sys, 'stdin', io.StringIO('test-password\n')), \
                patch('sys.stdout', io.StringIO()):
            self.assertEqual(agent.main([
                '--address', 'fmg.example', '--user', 'monitoring', '--password-stdin',
                '--exclude-adom', 'FortiWeb', '--exclude-adom', 'rootp',
            ]), 0)
        self.assertEqual(collect.call_args.args[3], ['FortiWeb', 'rootp'])

    def test_success_and_logout(self):
        """
        Verify success and logout.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        client = FakeClient()
        data = section(client)
        self.assertTrue(client.logged_out)
        self.assertEqual(data['api']['errors'], [])
        self.assertEqual(data['adoms']['data']['empty']['count'], 0)
        self.assertEqual(data['adoms']['data']['production / 7.4']['count'], 1)

    def test_auth_error_closes_session_and_emits_no_metrics(self):
        """
        Verify auth error closes session and emits no metrics.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        client = FakeClient({'login': 'denied'})
        data = section(client)
        self.assertTrue(client.logged_out)
        self.assertEqual(client.calls, ['login'])
        self.assertTrue(data['api']['errors'])
        result = list(license_checks.check_license({'levels': ('fixed', (80, 90))}, data))
        self.assertEqual(metrics(result), {})
        self.assertIn(check_types.State.UNKNOWN, states(result))

    def test_adom_failure_is_never_zero(self):
        """
        Verify ADOM failure is never zero.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        data = section(FakeClient({'/dvmdb/adom/empty/device': 'timeout'}))
        self.assertEqual([s.item for s in adoms_checks.discover_adoms(data)], ['empty', 'production / 7.4'])
        result = list(adoms_checks.check_adoms('empty', data))
        self.assertEqual(metrics(result), {})
        self.assertIn(check_types.State.UNKNOWN, states(result))

    def test_adom_device_breakdown(self):
        """
        Count devices independently per ADOM and separate FortiSASE from FortiGates.

        Input:
            None.

        Output:
            None. Checks summaries and metrics for shared, GUI-only and absent connectors.

        """
        connector = {'name': 'sase', 'os_type': 29, 'conn_status': 'down'}
        responses = {
            '/dvmdb/adom': [{'name': 'root', 'oid': 3}, {'name': 'branch'}],
            '/dvmdb/adom/root/device': [{'name': 'gate'}, connector],
            '/dvmdb/adom/branch/device': [{'name': 'other'}],
            '/gui/adoms/3/devices/items': {'byId': {'186': connector}},
            '/pm/config/adom/root/obj/wireless-controller/wtp': [{'wtp-id': 'ap1'}, {'wtp-id': 'ap2'}],
            '/pm/config/adom/root/obj/fsp/managed-switch': [{'switch-id': 'sw1'}],
            '/pm/config/adom/root/obj/extension-controller/extender': [{'id': 'ext1'}],
            '/pm/config/adom/branch/obj/fsp/managed-switch': 'denied',
        }
        data = section(FakeClient(responses))
        results = list(adoms_checks.check_adoms('root', data))
        summary = 'FortiGates: 1, FortiAPs: 2, FortiSwitches: 1, FortiExtenders: 1, FortiSASE: 1'
        self.assertEqual(results[0].summary, summary)
        self.assertEqual(results[0].details, summary)
        self.assertEqual(metrics(results), {'devices': 2, 'fmg_fortigates': 1, 'fmg_fortiap': 2,
                                           'fmg_fortiswitch': 1, 'fmg_fortiextender': 1, 'fmg_fortisase': 1})
        branch = list(adoms_checks.check_adoms('branch', data))
        self.assertEqual(branch[0].summary,
                         'FortiGates: 1, FortiAPs: 0, FortiSwitches: 0, FortiExtenders: 0, FortiSASE: 0')
        responses['/dvmdb/adom/root/device'] = [{'name': 'gate'}]
        gui_only = list(adoms_checks.check_adoms('root', section(FakeClient(responses))))
        self.assertEqual(gui_only[0].summary, summary)
        self.assertEqual(metrics(gui_only)['devices'], 1)

    def test_adom_counts_without_license_or_connector(self):
        """
        Count unique ADOM devices without global license data or a connector.

        Input:
            None.

        Output:
            None. Checks that duplicate access devices count once and absent FortiSASE counts as zero.

        """
        client = FakeClient({
            '/dvmdb/adom': [{'name': 'root'}],
            '/dvmdb/adom/root/device': [{'name': name} for name in ('gate1', 'gate2', 'gate3')],
            '/pm/config/adom/root/obj/wireless-controller/wtp': [
                {'wtp-id': name} for name in ('ap1', 'ap2', 'ap3', 'ap4', 'ap4')],
            '/pm/config/adom/root/obj/fsp/managed-switch': [{'switch-id': 'sw1'}],
            '/pm/config/adom/root/obj/extension-controller/extender': [{'id': 'ext1'}],
        })
        client.api_token = 'test'
        result = list(adoms_checks.check_adoms('root', section(client)))
        self.assertEqual(states(result), [check_types.State.OK])
        self.assertEqual(result[0].summary,
                         'FortiGates: 3, FortiAPs: 4, FortiSwitches: 1, FortiExtenders: 1, FortiSASE: 0')

    def test_empty_adom_is_valid_zero(self):
        """
        Verify zero counts for an empty ADOM.

        Input:
            None.

        Output:
            None. Checks the original ADOM metric and all five device types.

        """
        self.assertEqual(metrics(list(adoms_checks.check_adoms('empty', section()))),
                         {'devices': 0, 'fmg_fortigates': 0, 'fmg_fortiap': 0, 'fmg_fortiswitch': 0,
                          'fmg_fortiextender': 0, 'fmg_fortisase': 0})

    def test_gui_service_discovery_preserves_admin_errors(self):
        """
        Keep GUI services discoverable when an administrator query fails.

        Input:
            None.

        Output:
            None. Verifies discovery of the three remaining GUI services.

        """
        for data in (section(), section(FakeClient({'login': 'denied'})),
                     section(FakeClient({'/gui/sys/license': 'HTTP 400',
                                         '/gui/sys/resource/realtime': 'HTTP 400'}))):
            for module in (license_checks, support_checks, resources_checks):
                plugin = next(value for name, value in vars(module).items()
                              if name.startswith('check_plugin_'))
                self.assertEqual(len(list(plugin.discovery_function(data))), 1)

    def test_partial_failure_preserves_other_sections(self):
        """
        Verify partial failure preserves other sections.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        data = section(FakeClient({'/gui/sys/license': 'HTTP 403'}))
        self.assertEqual(data['resources']['data'], RESOURCES)
        self.assertIn(check_types.State.CRIT, states(list(api_checks.check_api(data))))

    def test_failed_adom_list_and_disappeared_adom(self):
        """
        Verify failed ADOM list and disappeared ADOM.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        data = section(FakeClient({'/dvmdb/adom': 'API error'}))
        self.assertEqual(list(adoms_checks.discover_adoms(data)), [])
        self.assertEqual(metrics(list(adoms_checks.check_adoms('empty', data))), {})
        self.assertIn(check_types.State.UNKNOWN, states(list(adoms_checks.check_adoms('removed', section()))))

    def test_invalid_list_is_error_and_logout_failure_reported(self):
        """
        Verify invalid list is error and logout failure reported.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        data = section(FakeClient({'/dvmdb/adom': {}, 'logout': 'timeout'}))
        self.assertIn('error', data['adoms'])
        self.assertTrue(any('Logout failed' in error for error in data['api']['errors']))

    def test_json_serialization_preserves_adom_names(self):
        """
        Verify json serialization preserves ADOM names.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        original = section()
        self.assertEqual(api_checks.parse_fortimanager([[json.dumps(original)]]), original)
        self.assertTrue(api_checks.parse_fortimanager([['invalid']])['api']['errors'])


class TransportTests(unittest.TestCase):
    """
    Regression tests for Transport.

    Input:
        Test method selected by the unittest runner.

    Output:
        TransportTests instance.
    """
    def client(self, payload):
        """
        Create a transport client with the supplied fake response.

        Input:
            payload: API response payload.

        Output:
            API client configured with a mock opener.
        """
        client = agent.Client('fortimanager.example')
        self.requests = []

        def response(request, timeout):
            """
            Supply a deterministic HTTP response for the transport test.

            Input:
                request: HTTP request supplied to the transport double.
                timeout: Maximum wait time in seconds.

            Output:
                Context manager or response double used by the mocked opener.
            """
            self.requests.append(request)
            if isinstance(payload, Exception):
                raise payload
            return io.BytesIO(json.dumps(payload).encode())

        client.opener = types.SimpleNamespace(open=response)
        return client

    def test_service_name_prefixes(self):
        """
        Check the product prefix of every service and the rendered interface name.

        Input:
            None.

        Output:
            None. Verifies service names without requiring a running Checkmk site.

        """
        for path in (FAMILY / 'agent_based').glob('*.py'):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.keyword) and node.arg == 'service_name':
                    self.assertTrue(ast.literal_eval(node.value).startswith('FortiManager '), path)
        template = interface_checks.check_plugin_fortimanager_interfaces.service_name
        self.assertEqual(template % 'port1', 'FortiManager Interface port1')

    def test_interface_api(self):
        """
        Join port settings and faceplate samples by name using the two HTTPS transports.

        Input:
            None.

        Output:
            None. Checks request format, filtering, link discovery, counters and rates.

        """
        config = [{'name': 'port1', 'type': 1, 'status': 16, 'ip': ['192.0.2.1', '255.255.255.0'],
                   'alias': 'WAN', 'allowaccess': 7}, {'name': 'port2', 'status': 16}]
        live = [{'name': 'port2', 'up': 0}, {'name': 'port1', 'up': 1, 'bandwidth': 'Auto',
                'received': 1257885154, 'sent': 5219553002}]
        client = self.client({})
        client.session = 'fixture'
        responses = [
            {'code': 0, 'data': {'result': [{'status': {'code': 0}, 'data': config}]}},
            {'result': [{'status': {'code': 0}, 'data': live}]},
        ]
        with patch.object(client.opener, 'open', side_effect=[
                io.BytesIO(json.dumps(data).encode()) for data in responses]) as transport:
            ports = agent.collect_interfaces(client)
        requests = [call.args[0] for call in transport.call_args_list]
        self.assertEqual(json.loads(requests[0].data)['params'][0]['url'], '/cli/global/system/interface')
        self.assertEqual(json.loads(requests[1].data), {'method': 'get', 'url': '/gui/sys/faceplate'})
        self.assertEqual(requests[1].get_header('Cookie'), 'CURRENT_SESSION=fixture')
        self.assertNotIn('allowaccess', ports['data']['port1'])
        data = {'interfaces': ports}
        self.assertEqual([s.item for s in interface_checks.discover_interfaces(data)], ['port1'])
        with patch.object(interface_checks, 'get_value_store', return_value={}), \
                patch.object(interface_checks, 'get_rate', side_effect=[125, 0]) as rates:
            results = list(interface_checks.check_interfaces('port1', data))
        self.assertEqual(rates.call_args_list[1].args[3], 5219553002)
        self.assertEqual(metrics(results), {'fmg_if_in_bps': 1000, 'fmg_if_out_bps': 0})
        self.assertIn('Address: 192.0.2.1/24', [r.summary for r in results if hasattr(r, 'summary')])
        self.assertIn(check_types.State.CRIT, states(list(interface_checks.check_interfaces('port2', data))))
        self.assertEqual(next(interface_checks.check_interfaces('missing', data)).state, check_types.State.UNKNOWN)

    def test_interface_modes(self):
        """
        Verify token restrictions, unavailable faceplate data, rate resets and numeric capacity.

        Input:
            None.

        Output:
            None. Checks partial failures, optional fields and per-direction utilization.

        """
        client = FakeClient({'/cli/global/system/interface': [{'name': 'port1', 'status': 'up'}],
                             '/gui/sys/faceplate': 'denied'})
        token_client = FakeClient({})
        token_client.api_token = 'test-token'
        data = agent.collect(token_client, None, None)
        self.assertNotIn('interfaces', data)
        self.assertFalse(any(call[0] in ('/cli/global/system/interface', '/gui/sys/faceplate')
                             for call in token_client.calls if isinstance(call, tuple)))
        self.assertEqual(list(interface_checks.discover_interfaces(data)), [])
        data['interfaces'] = {'config_only': True, 'data': {'port1': {'status': 'up'}}}
        self.assertEqual(list(interface_checks.discover_interfaces(data)), [])
        ports = agent.collect_interfaces(client)
        data = {'interfaces': ports, 'api': {'errors': []}}
        self.assertEqual(next(api_checks.check_api(data)).state, check_types.State.WARN)
        self.assertEqual([s.item for s in interface_checks.discover_interfaces(data)], ['port1'])
        self.assertIn(check_types.State.UNKNOWN, states(list(interface_checks.check_interfaces('port1', data))))
        ports['data']['port1'].update(up=1, bandwidth='1000 Mbps/Full Duplex', received=10, sent=2,
                                    rx_packets=5, tx_packets=0)
        with patch.object(interface_checks, 'get_value_store', return_value={}), \
                patch.object(interface_checks, 'get_rate', side_effect=[12500000, 0, 3, 0]):
            values = metrics(list(interface_checks.check_interfaces('port1', data)))
        self.assertEqual(values['fmg_if_in_usage'], 10)
        self.assertEqual(values['fmg_if_rx_packets'], 3)
        with patch.object(interface_checks, 'get_value_store', return_value={}), \
                patch.object(interface_checks, 'GetRateError', ValueError), \
                patch.object(interface_checks, 'get_rate', side_effect=ValueError):
            self.assertEqual(metrics(list(interface_checks.check_interfaces('port1', data))), {})

    def test_token_collection_skips_login_logout_and_authenticates_all_requests(self):
        """
        Verify bearer authentication on every request without session login or logout.

        Input:
            None.

        Output:
            None. Verifies token authentication, device group collection and skipped GUI services.

        """
        client = self.client({})
        client.api_token = 'test-api-token'

        def respond(request, timeout):
            """
            Validate the outgoing bearer request and return a simulated JSON-RPC response.

            Input:
                request: Outbound HTTP request.
                timeout: Request timeout in seconds.

            Output:
                A simulated JSON-RPC response after verifying authentication headers.
            """
            self.requests.append(request)
            self.assertEqual(request.get_header('Authorization'), 'Bearer test-api-token')
            self.assertIsNone(request.get_header('Cookie'))
            self.assertTrue(request.full_url.endswith('/jsonrpc'))
            body = json.loads(request.data)
            self.assertNotIn('session', body)
            self.assertNotIn('test-api-token', request.full_url)
            self.assertNotIn('test-api-token', json.dumps(body))
            url = body['url'] if 'url' in body else body['params'][0]['url']
            payloads = {
                '/sys/status': SYSTEM, '/dvmdb/adom': [{'name': 'root'}],
                '/dvmdb/adom/root/device': [],
            }
            return io.BytesIO(json.dumps({'result': [{'status': {'code': 0},
                'data': payloads.get(url, [])}]}).encode())

        client.opener = types.SimpleNamespace(open=respond)
        data = agent.collect(client, None, None)
        self.assertEqual(data['api']['errors'], [])
        self.assertEqual(len(self.requests), 10)
        self.assertIn('disabled', data['license'])
        self.assertIn('disabled', data['resources'])
        self.assertEqual([service.item for service in system_checks.discover_system(data)],
                         list(system_checks.SYSTEM_FIELDS))
        self.assertEqual([service.item for service in adoms_checks.discover_adoms(data)], ['root'])
        self.assertEqual(states(list(api_checks.check_api(data))), [check_types.State.OK])
        for module in (license_checks, support_checks, resources_checks):
            plugin = next(value for name, value in vars(module).items()
                          if name.startswith('check_plugin_'))
            self.assertEqual(list(plugin.discovery_function(data)), [])
        self.assertIsNone(client.session)

    def test_invalid_tokens_are_rejected_without_echoing_secret(self):
        """
        Check that invalid token diagnostics omit the supplied secret.

        Input:
            Malformed bearer tokens.

        Output:
            Validation fails without revealing the token.
        """
        for token in ('', 'secret\r\nInjected: value', 'secret token', 'secreté'):
            with self.subTest(token=token), self.assertRaises(agent.APIError) as error:
                agent.Client('fortimanager.example', api_token=token)
            self.assertNotIn('secret', str(error.exception))

    def test_token_cli_reads_secret_from_stdin_without_username(self):
        """
        Read a token from standard input without requiring a username.

        Input:
            None.

        Output:
            None. Verifies token authentication, device group collection and skipped GUI services.

        """
        client = self.client({'result': [{'status': {'code': -11, 'message': 'secret'}}]})
        client.api_token = 'test-api-token'
        with patch.object(agent, 'Client', return_value=client) as constructor, \
                patch.object(agent.sys, 'stdin', io.StringIO('test-api-token\n')), \
                patch.object(agent.sys, 'stdout', io.StringIO()) as output:
            self.assertEqual(agent.main(['--address', 'fmg.example', '--api-token-stdin']), 0)
        self.assertEqual(constructor.call_args.kwargs['api_token'], 'test-api-token')
        self.assertNotIn('test-api-token', output.getvalue())
        self.assertNotIn('secret', output.getvalue())
        self.assertEqual(len(self.requests), 2)

    def test_login_and_cookie_and_logout(self):
        """
        Verify login and cookie and logout.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        client = self.client({'session': 'session-test', 'result': [{'status': {'code': 0}, 'data': {}}]})
        client.login('test-user', 'test-password')
        login = json.loads(self.requests[0].data)
        self.assertEqual(login['params'][0]['data']['passwd'], 'test-password')
        client.call('/gui/sys/license', gui=True)
        self.assertEqual(self.requests[-1].get_header('Cookie'), 'CURRENT_SESSION=session-test')
        self.assertTrue(self.requests[-1].full_url.endswith('/cgi-bin/module/flatui_proxy'))
        self.assertEqual(json.loads(self.requests[-1].data), {'method': 'get', 'url': '/gui/sys/license'})
        client.call('/gui/sys/resource/realtime', gui=True)
        self.assertEqual(json.loads(self.requests[-1].data), {'method': 'get', 'url': '/gui/sys/resource/realtime'})
        client.logout()
        self.assertIsNone(client.session)
        self.assertEqual(json.loads(self.requests[-1].data)['params'][0]['url'], '/sys/logout')
        self.assertEqual(json.loads(self.requests[-1].data)['session'], 'session-test')

    def test_sase_request_envelopes(self):
        """
        Verify the GUI device query and JSON-RPC scope for FortiSASE.

        Input:
            None.

        Output:
            None. Checks the serialized requests sent to the mocked API.

        """
        client = self.client({'result': [{'status': {'code': 0}, 'data': {}}]})
        params = {'os_type': 29, 'fields': ['all', {'vdoms': ['all']}]}
        url = '/gui/adoms/3/devices/items'
        client.call(url, gui=True, method='getByOsType', gui_params=params)
        self.assertEqual(json.loads(self.requests[-1].data),
                         {'method': 'getByOsType', 'url': url, 'params': params})
        scope = {'name': 'sase', 'vdom': 'root'}
        client.call('/pm/config/adom/root/obj/fmg/sase-manager/status', scope=scope)
        self.assertEqual(json.loads(self.requests[-1].data)['params'][0]['scope member'], scope)

    def test_gui_proxy_rejects_old_envelope_regression(self):
        """
        Verify gui proxy rejects old envelope regression.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        client = agent.Client('fortimanager.example')

        def respond(request, timeout):
            """
            Supply a deterministic HTTP response for the transport test.

            Input:
                request: HTTP request supplied to the transport double.
                timeout: Maximum wait time in seconds.

            Output:
                Context manager or response double used by the mocked opener.
            """
            body = json.loads(request.data)
            if request.full_url.endswith('/jsonrpc'):
                self.assertIn('params', body)
                return io.BytesIO(json.dumps({'session': 'fake-session', 'result': [{'status': {'code': 0}}]}).encode())
            if body != {'method': 'get', 'url': '/gui/sys/license'}:
                raise HTTPError(request.full_url, 404, 'Not found', {}, None)
            self.assertEqual(request.get_header('Cookie'), 'CURRENT_SESSION=fake-session')
            return io.BytesIO(json.dumps({'result': [{'data': LICENSE_76, 'id': None,
                'status': {'code': 0, 'message': ''}, 'url': '/gui/sys/license'}]}).encode())

        client.opener = types.SimpleNamespace(open=respond)
        client.login('test-user', 'test-password')
        self.assertEqual(client.call('/gui/sys/license', gui=True), LICENSE_76)
        client.logout()

    def test_api_status_missing_and_error_and_null_data(self):
        """
        Verify API status missing and error and null data.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        for payload in ({}, {'result': [{'status': {'code': -11, 'message': 'sensitive'}}]},
                        {'result': [{'data': []}]}, {'result': [{'status': {'code': 0}, 'data': None}]}):
            with self.subTest(payload=payload), self.assertRaises(agent.APIError) as error:
                self.client(payload).call('/test')
            self.assertNotIn('sensitive', str(error.exception))

    def test_http_and_timeout(self):
        """
        Verify http and timeout.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        for exception in (HTTPError('https://host', 401, 'secret', {}, None),
                          URLError('secret'), TimeoutError('secret')):
            with self.subTest(exception=exception), self.assertRaises(agent.APIError) as error:
                self.client(exception).call('/test')
            self.assertNotIn('secret', str(error.exception))

    def test_login_without_session_fails(self):
        """
        Verify login without session fails.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        with self.assertRaises(agent.APIError):
            self.client({'result': [{'status': {'code': 0}}]}).login('u', 'p')

    def test_ipv6_address_and_tls_default(self):
        """
        Verify ipv6 address and tls default.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        self.assertEqual(agent.Client('::1').base, 'https://[::1]:443')
        with self.assertRaises(agent.APIError):
            agent.Client('https://invalid')


class CheckTests(unittest.TestCase):
    """
    Regression tests for Check.

    Input:
        Test method selected by the unittest runner.

    Output:
        CheckTests instance.
    """
    def test_host_ha_mode_label(self):
        """
        Verify the reported FortiManager HA mode is normalized to shared labels.

        Input:
            None.

        Output:
            None. Checks standalone spellings, primary and secondary modes and missing values.

        """
        for mode, expected in (
            ('Stand Alone', 'standalone'),
            ('Stand-Alone', 'standalone'),
            ('standalone', 'standalone'),
            ('Primary', 'active-passive'),
            ('Secondary', 'active-passive'),
            ('a-p', 'active-passive'),
            ('Active Passive', 'active-passive'),
            ('a-a', 'active-active'),
            ('Active Active', 'active-active'),
            ('unknown', None),
            (None, None),
        ):
            data = {'system': {'data': {'HA Mode': mode}}}
            with patch.object(api_checks, 'HostLabel', lambda key, value: (key, value)):
                labels = dict(api_checks.host_labels_fortimanager(data))
            self.assertEqual(labels.get('fortinet/ha_mode'), expected)

    def test_host_model_labels(self):
        """
        Verify normalized FortiManager model labels for virtual and hardware appliances.

        Input:
            None.

        Output:
            None. Checks model, deployment and version labels for reported platform types.

        """
        for platform, model, deployment in (
            ('FMG-VM64', 'FMG-VM', 'virtual'),
            ('FMG-VM64-KVM', 'FMG-VM', 'virtual'),
            ('FMGVM64', 'FMG-VM', 'virtual'),
            ('FortiManager-VM', 'FMG-VM', 'virtual'),
            ('FMG-200G', 'FMG-200G', 'hardware'),
            ('fmg200g', 'FMG-200G', 'hardware'),
            ('200G', 'FMG-200G', 'hardware'),
            ('FortiManager 200G', 'FMG-200G', 'hardware'),
            (' unknown ', None, None),
            ('', None, None),
            (None, None, None),
        ):
            data = {'system': {'data': {'Platform Type': platform, 'Version': 'v7.6.9'}}}
            with patch.object(api_checks, 'HostLabel', lambda key, value: (key, value)):
                labels = dict(api_checks.host_labels_fortimanager(data))
            self.assertEqual(labels.get('fortinet/model'), model)
            self.assertEqual(labels.get('fortinet/deployment'), deployment)
            self.assertEqual(labels['fortinet/version'], '7.6.9')

    def test_license_levels_and_counts(self):
        """
        Verify license levels and counts.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        result = list(license_checks.check_license({'levels': ('fixed', (80, 90))}, section()))
        self.assertEqual(metrics(result), {'used_devices': 8, 'licensed_devices': 10,
                                           'free_devices': 2, 'utilization_percent': 80})
        self.assertIn(check_types.State.WARN, states(result))
        data = section()
        data['license']['data']['current_num_dev'] = 11
        result = list(license_checks.check_license({'levels': ('no_levels', None)}, data))
        self.assertIn(check_types.State.CRIT, states(result))

    def test_zero_capacity_not_divided_and_missing_not_zero(self):
        """
        Verify zero capacity not divided and missing not zero.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        for maximum in (0, None, -1):
            data = section()
            data['license']['data']['max_num_dev'] = maximum
            result = list(license_checks.check_license({'levels': ('fixed', (80, 90))}, data))
            self.assertNotIn('utilization_percent', metrics(result))

    def test_bad_numbers(self):
        """
        Verify bad numbers.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        for value in (True, None, 'nan', 'inf', 'unexpected', []):
            self.assertIsNone(common.number(value))
        self.assertEqual(common.number('0%'), 0)
        self.assertIsNone(common.count(1.5))

    def test_resources_units_and_missing_used(self):
        """
        Verify resources units and missing used.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        params = copy.deepcopy(resources_checks.check_plugin_fortimanager_resources.check_default_parameters)
        result = list(resources_checks.check_resources(params, section()))
        self.assertEqual(metrics(result)['fmg_memory_used'], 512 * 1024)
        self.assertEqual(metrics(result)['fmg_memory_free'], 512 * 1024)
        data = section()
        del data['resources']['data']['memory_used']
        result = list(resources_checks.check_resources(params, data))
        self.assertNotIn('fmg_memory_used', metrics(result))
        self.assertEqual(metrics(result)['fmg_cpu_percent'], 12)
        self.assertIn(check_types.State.UNKNOWN, states(result))

    def test_support_dates_status_and_expiry(self):
        """
        Verify support dates status and expiry.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        self.assertEqual(support_checks.expiry_date('Registered 2020-01-01, expires on 2030-12-31').isoformat(), '2030-12-31')
        for text in ('Expiry: 2030/12/31', '31-Dec-2030', 'Dec 31, 2030'):
            self.assertEqual(support_checks.expiry_date(text).isoformat(), '2030-12-31')
        self.assertIsNone(support_checks.expiry_date('invalid'))
        params = support_checks.check_plugin_fortimanager_support.check_default_parameters
        data = section()
        data['license']['data']['licenses']['FMWR']['status'] = 1
        self.assertIn(check_types.State.UNKNOWN, states(list(support_checks.check_support(params, data))))
        params = dict(params, valid_statuses=['1'])
        self.assertEqual(set(states(list(support_checks.check_support(params, data)))), {check_types.State.OK})
        yesterday = datetime.now(timezone.utc).date() - timedelta(days=1)
        data['license']['data']['licenses']['FMWR']['txt'] = yesterday.isoformat()
        self.assertIn(check_types.State.CRIT, states(list(support_checks.check_support(params, data))))

    def test_compact_system_info(self):
        """
        Verify System Summary discovery and serial numbers in the summary and details.

        Input:
            None.

        Output:
            None. Checks discovery, labeled summary and details, missing fields and API failures.

        """
        plugin = system_checks.check_plugin_fortimanager_system_info
        self.assertEqual(plugin.service_name, 'FortiManager System Summary')
        fields = {'Hostname': 'TEST-01', 'Platform Type': 'FMG-VM64', 'Serial Number': 'TEST123',
                  'HA Mode': 'Stand Alone'}
        data = section(FakeClient({'/sys/status': fields}))
        self.assertEqual(len(list(plugin.discovery_function(data))), 1)
        result, = plugin.check_function(data)
        self.assertEqual(result.state, check_types.State.OK)
        self.assertEqual(result.summary, 'Hostname: TEST-01, Platform Model: FMG-VM64, SN: TEST123, HA: Stand Alone')
        self.assertEqual(result.details, 'Hostname: TEST-01\nPlatform Model: FMG-VM64\nSerial Number: TEST123\nHA Mode: Stand Alone')
        del data['system']['data']['HA Mode']
        partial, = plugin.check_function(data)
        self.assertEqual(partial.summary, 'Hostname: TEST-01, Platform Model: FMG-VM64, SN: TEST123, HA: unavailable')
        failed, = plugin.check_function(section(FakeClient({'/sys/status': 'denied'})))
        self.assertEqual(failed.state, check_types.State.UNKNOWN)

    def test_system_ha_serials(self):
        """
        Show distinct cluster serials in the summary and details and retain local data on HA query failure.

        Input:
            None.

        Output:
            None. Checks primary, secondary, standalone and restricted access responses.

        """
        ha = {'Primary': 'node-a, SN-A, 192.0.2.1',
              'members': [{'Serial Number': 'SN-B', 'IP': '192.0.2.2'}]}
        for mode, local in (('Primary', 'SN-A'), ('Secondary', 'SN-B')):
            client = FakeClient({'/sys/status': {'HA Mode': mode, 'Serial Number': local},
                                 '/sys/ha/status': ha})
            data = section(client)
            result, = system_checks.check_system_info(data)
            self.assertEqual(result.state, check_types.State.OK)
            for serial in ('SN-A', 'SN-B'):
                self.assertEqual(result.details.count(serial), 1)
                self.assertEqual(result.summary.count(serial), 1)
            self.assertNotIn('192.0.2.', str(data['system']))
        client = FakeClient({'/sys/status': {'HA Mode': 'Stand Alone', 'Serial Number': 'SN-A'}})
        result, = system_checks.check_system_info(section(client))
        self.assertIn('Serial Number: SN-A', result.details)
        self.assertNotIn(('/sys/ha/status', {'verbose': True}), client.calls)
        data = section(FakeClient({'/sys/status': {'HA Mode': 'Active-Passive', 'Serial Number': 'SN-A'},
                                   '/sys/ha/status': 'denied'}))
        result, = system_checks.check_system_info(data)
        self.assertIn('Serial Number: SN-A', result.details)
        self.assertIn('HA peer serial numbers: unavailable', result.details)

    def test_system_missing_data_is_unknown(self):
        """
        Check version monitoring and label discovery with missing system data.

        Input:
            None.

        Output:
            None. Verifies UNKNOWN for a missing version and omission of unavailable labels.

        """
        data = section(FakeClient({'/sys/status': {'Hostname': ' ', 'Serial Number': None}}))
        self.assertEqual(states(list(system_checks.check_system('Version', data))), [check_types.State.UNKNOWN])
        with patch.object(api_checks, 'HostLabel', lambda key, value: (key, value)):
            labels = dict(api_checks.host_labels_fortimanager(data))
        self.assertNotIn('fortinet/hostname', labels)
        self.assertNotIn('fortinet/serial_number', labels)

    def test_system_version_and_identity_labels(self):
        """
        Keep version and platform labels without publishing hostname or serial number.

        Input:
            None.

        Output:
            None. Checks discovery, identity labels and version status during API failure.

        """
        data = section(FakeClient({'/sys/status': {
            'Hostname': 'FMG-01', 'Serial Number': 'TEST123', 'HA Mode': 'Stand Alone',
            'Platform Type': 'FMG-VM64', 'Version': 'v7.6.9'}}))
        self.assertEqual([s.item for s in system_checks.discover_system(data)], ['Version'])
        self.assertEqual(states(list(system_checks.check_system('Version', data))), [check_types.State.OK])
        with patch.object(api_checks, 'HostLabel', lambda key, value: (key, value)):
            labels = dict(api_checks.host_labels_fortimanager(data))
        self.assertNotIn('fortinet/hostname', labels)
        self.assertNotIn('fortinet/serial_number', labels)
        self.assertEqual(labels['fortinet/ha_mode'], 'standalone')
        self.assertEqual(labels['fortinet/model'], 'FMG-VM')
        self.assertEqual(labels['fortinet/deployment'], 'virtual')
        self.assertEqual(labels['fortinet/version'], '7.6.9')
        failed = section(FakeClient({'/sys/status': 'HTTP 403'}))
        self.assertEqual([s.item for s in system_checks.discover_system(failed)], ['Version'])
        self.assertIn(check_types.State.UNKNOWN, states(list(system_checks.check_system('Version', failed))))
        self.assertIn(check_types.State.UNKNOWN, states(list(system_checks.check_system(None, data))))

    def test_device_group_capacity(self):
        """
        Verify global usage including groups in excluded ADOMs.

        Input:
            None.

        Output:
            None. Checks default rule behavior, formatted utilization, metrics and incomplete responses.

        """
        plugin = system_checks.check_plugin_fortimanager_device_groups
        self.assertEqual(plugin.service_name, 'FortiManager Device Groups')
        groups = {'/dvmdb/adom/empty/group': [{'name': 'west', 'type': 'normal'}],
                  '/dvmdb/adom/production%20%2F%207.4/group': [
                      {'name': 'west', 'type': 'normal'}, {'name': 'All_FortiGate', 'type': 'default'}]}
        data = agent.collect(FakeClient(groups), 'user', 'password', ['empty'])
        self.assertEqual(len(list(plugin.discovery_function(data))), 1)
        result = list(plugin.check_function(plugin.check_default_parameters, data))
        self.assertEqual(result[0].summary, 'Used: 2, Maximum: 3, Free: 1, Utilization: 66.67%')
        self.assertEqual(states(result), [check_types.State.OK])
        self.assertEqual(metrics(result), {'fmg_device_groups': 2, 'fmg_max_device_groups': 3,
                                           'fmg_free_device_groups': 1, 'fmg_device_groups_utilization': 200 / 3})
        empty = list(plugin.check_function(plugin.check_default_parameters, section()))
        self.assertEqual(empty[0].summary, 'Used: 0, Maximum: 3, Free: 3, Utilization: 0.00%')
        for overrides in ({'/dvmdb/adom/empty/group': 'denied'}, {'/dvmdb/adom': 'timeout'},
                          {'/sys/status': {'Max Number of Device Groups': 0}}, {'/sys/status': 'timeout'}):
            result = list(plugin.check_function(plugin.check_default_parameters, section(FakeClient(overrides))))
            self.assertEqual(states(result), [check_types.State.UNKNOWN])
            self.assertNotIn('fmg_device_groups_utilization', metrics(result))

    def test_device_groups_full_state(self):
        """
        Apply the configured state only when no device group capacity remains.

        Input:
            None.

        Output:
            None. Checks the default, all three choices, overflow and recovery.

        """
        plugin = system_checks.check_plugin_fortimanager_device_groups
        self.assertEqual(plugin.check_ruleset_name, 'fortimanager_device_groups')
        self.assertEqual(plugin.check_default_parameters, {'full_state': 'ok'})
        data = section()
        for choice, expected in (('ok', check_types.State.OK), ('warn', check_types.State.WARN),
                                 ('crit', check_types.State.CRIT)):
            for used in (3, 4, 2):
                data['device_groups']['data']['used'] = used
                result = list(plugin.check_function({'full_state': choice}, data))
                self.assertEqual(states(result), [expected if used >= 3 else check_types.State.OK])
                self.assertEqual(metrics(result)['fmg_free_device_groups'], max(0, 3 - used))

    def test_only_per_adom_device_services(self):
        """
        Retain per-ADOM device discovery without the global count service.

        Input:
            None.

        Output:
            None. Checks service names and the absence of the global count metric.

        """
        data = section()
        plugin = adoms_checks.check_plugin_fortimanager_adoms
        items = [service.item for service in plugin.discovery_function(data)]
        self.assertEqual([plugin.service_name % item for item in items],
                         ['FortiManager ADOM empty Devices', 'FortiManager ADOM production / 7.4 Devices'])
        self.assertFalse(hasattr(adoms_checks, 'check_plugin_fortimanager_adom'))
        for item in items:
            self.assertNotIn('fmg_adoms', metrics(list(plugin.check_function(item, data))))

    def test_fortimanager_76_license_and_support(self):
        """
        Verify FortiManager 76 license and support.

        Input:
            None.

        Output:
            None. Checks the expected service states and metrics.

        """
        data = section(FakeClient({'/gui/sys/license': LICENSE_76}))
        result = list(license_checks.check_license({'levels': ('fixed', (80, 90))}, data))
        self.assertEqual(metrics(result), {'used_devices': 3, 'licensed_devices': 3,
                                           'free_devices': 0, 'utilization_percent': 100})
        self.assertIn(check_types.State.CRIT, states(result))
        support = list(support_checks.check_support(support_checks.check_plugin_fortimanager_support.check_default_parameters, data))
        self.assertEqual(set(states(support)), {check_types.State.OK})
        self.assertEqual(metrics(support)['fmg_support_days'],
                         (datetime(2028, 6, 14).date() - datetime.now(timezone.utc).date()).days)

    def test_support_fmwr_preferred(self):
        """
        Verify that FMWR takes precedence when checking support.

        Input:
            None.

        Output:
            None. Checks that expired firmware support is critical.

        """
        data = section(FakeClient({'/gui/sys/license': LICENSE_76}))
        data['license']['data']['licenses']['FMWR'] = {'status': 'expired', 'txt': 'Expires 2020-01-01'}
        support = list(support_checks.check_support(support_checks.check_plugin_fortimanager_support.check_default_parameters, data))
        self.assertIn(check_types.State.CRIT, states(support))


class IntegrationTests(unittest.TestCase):
    """
    Check rule migration, agent arguments and plug-in registration.

    Input:
        Test method selected by the unittest runner.

    Output:
        IntegrationTests instance.
    """
    def test_rule_migration_removes_address_and_ca_overrides(self):
        """
        Migrate saved rules without retaining removed address or CA bundle settings.

        Input:
            Legacy rule settings with address and CA bundle overrides.

        Output:
            None; assertions verify migration, input preservation and form fields.
        """
        tree = ast.parse((FAMILY / 'rulesets' / 'special_agent.py').read_text())
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
        namespace = {}
        exec(compile(ast.Module(body=[node for node in functions if node.name == 'migrate_parameters'],
                                type_ignores=[]), '<rule migration>', 'exec'), namespace)
        original = {
            'user': 'monitoring', 'password': 'password-reference',
            'address': 'old-target.example', 'port': 8443,
            'ca_file': '/obsolete/ca-bundle.pem',
        }
        snapshot = copy.deepcopy(original)
        migrated = namespace['migrate_parameters'](original)
        self.assertEqual(original, snapshot)
        self.assertNotIn('address', migrated)
        self.assertNotIn('ca_file', migrated)
        self.assertEqual(migrated['authentication'],
                         ('password', {'user': original['user'], 'password': original['password']}))
        self.assertNotIn('user', migrated)
        self.assertNotIn('password', migrated)
        self.assertEqual(namespace['migrate_parameters'](migrated), migrated)
        token_rule = dict(original, auth_method='token')
        self.assertEqual(namespace['migrate_parameters'](token_rule)['authentication'],
                         ('token', original['password']))
        self.assertEqual(migrated['port'], 8443)
        form = next(node for node in functions if node.name == 'parameter_form')
        dictionary = next(node.value for node in form.body if isinstance(node, ast.Return))
        elements = next(keyword.value for keyword in dictionary.keywords if keyword.arg == 'elements')
        self.assertNotIn('address', [ast.literal_eval(key) for key in elements.keys])
        self.assertNotIn('ca_file', [ast.literal_eval(key) for key in elements.keys])

    def test_agent_target_uses_host_configuration(self):
        """
        Ignore removed overrides and resolve the target from the Checkmk host.

        Input:
            Host configurations with or without a primary address and a saved override.

        Output:
            None; assertions verify API command arguments and secret identity.
        """
        api = types.ModuleType('cmk.server_side_calls.v1')
        api.Secret = type('Secret', (), {})
        api.SpecialAgentCommand = lambda **kwargs: types.SimpleNamespace(**kwargs)
        api.SpecialAgentConfig = lambda **kwargs: types.SimpleNamespace(**kwargs)
        api.noop_parser = lambda value: value
        with patch.dict(sys.modules, {'cmk.server_side_calls.v1': api}):
            calls = load('fmg_command_test', FAMILY / 'server_side_calls' / 'fortimanager.py')
        secret = api.Secret()
        params = {
            'user': 'monitoring', 'password': secret, 'address': 'old-target.example',
            'ca_file': '/obsolete/ca-bundle.pem',
            'exclude_adoms': ['FortiWeb', 'rootp'],
        }
        for primary, expected in (('192.0.2.10', '192.0.2.10'), ('', 'fmg.example')):
            with self.subTest(primary=primary):
                host = types.SimpleNamespace(
                    primary_ip_config=types.SimpleNamespace(address=primary), name='fmg.example',
                )
                command, = calls.commands(params, host)
                args = command.command_arguments
                self.assertEqual(args[:2], ['--address', expected])
                self.assertNotIn('old-target.example', args)
                self.assertNotIn('--ca-file', args)
                self.assertNotIn('/obsolete/ca-bundle.pem', args)
                self.assertNotIn('--no-cert-check', args)
                self.assertIs(args[args.index('--password-id') + 1], secret)
                self.assertEqual(args.count('--address'), 1)
                self.assertEqual(args.count('--exclude-adom'), 2)
                self.assertEqual([args[index + 1] for index, value in enumerate(args)
                                  if value == '--exclude-adom'], ['FortiWeb', 'rootp'])

    def test_token_command_preserves_secret_reference_and_omits_password_login(self):
        """
        Keep the token reference intact and omit password login arguments.

        Input:
            A token rule containing a secret reference.

        Output:
            The command retains the reference and omits password arguments.
        """
        api = types.ModuleType('cmk.server_side_calls.v1')
        api.Secret = type('Secret', (), {})
        api.SpecialAgentCommand = lambda **kwargs: types.SimpleNamespace(**kwargs)
        api.SpecialAgentConfig = lambda **kwargs: types.SimpleNamespace(**kwargs)
        api.noop_parser = lambda value: value
        with patch.dict(sys.modules, {'cmk.server_side_calls.v1': api}):
            calls = load('fmg_token_command_test', FAMILY / 'server_side_calls' / 'fortimanager.py')
        secret = api.Secret()
        host = types.SimpleNamespace(primary_ip_config=types.SimpleNamespace(address='192.0.2.10'))
        params = {'auth_method': 'token', 'password': secret}
        command, = calls.commands(params, host)
        args = command.command_arguments
        self.assertIs(args[args.index('--api-token-id') + 1], secret)
        self.assertNotIn('--user', args)
        self.assertNotIn('--password-id', args)
        nested_command, = calls.commands({'authentication': ('token', secret)}, host)
        self.assertEqual(nested_command.command_arguments, args)
        nested_admin, = calls.commands({'authentication': (
            'password', {'user': 'monitoring', 'password': secret})}, host)
        self.assertIs(nested_admin.command_arguments[
            nested_admin.command_arguments.index('--password-id') + 1], secret)
        self.assertIn('monitoring', nested_admin.command_arguments)
        with self.assertRaises(TypeError):
            list(calls.commands(dict(params, password='plaintext-token'), host))
        with self.assertRaises(ValueError):
            list(calls.commands(dict(params, auth_method='password'), host))

    def test_new_rule_exclusion_defaults_preserve_existing_rules(self):
        """
        Prefill new rules while retaining saved, empty and disabled exclusions.

        Input:
            Checkmk 2.4 and 2.5 extended-form constructor contracts and saved rules.

        Output:
            None; assertions verify the requested defaults and migration behavior.
        """
        from dataclasses import make_dataclass

        expected = ['FortiAnalyzer', 'FortiAuthenticator', 'FortiCache', 'FortiCarrier', 'FortiClient', 'FortiDDoS', 'FortiDeceptor', 'FortiFirewall', 'FortiFirewallCarrier', 'FortiMail', 'FortiManager', 'FortiProxy', 'FortiSandbox', 'FortiWeb', 'Syslog', 'Unmanaged_Devices', 'others', 'rootp']
        tree = ast.parse((FAMILY / 'rulesets' / 'special_agent.py').read_text())
        definitions = [node for node in tree.body if isinstance(node, ast.FunctionDef) or (
            isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and
            target.id == 'DEFAULT_EXCLUDED_ADOMS' for target in node.targets))]
        namespace = {
            'Title': str, 'Help': str,
            'DefaultValue': lambda value: types.SimpleNamespace(value=value),
            'DictElement': lambda parameter_form, required=False: types.SimpleNamespace(
                parameter_form=parameter_form, required=required),
            'validators': types.SimpleNamespace(
                LengthInRange=lambda **kwargs: None, NetworkPort=lambda: None,
                NumberInRange=lambda **kwargs: None),
            'migrate_to_password': lambda value: value,
        }
        for name in ('Dictionary', 'CascadingSingleChoice', 'CascadingSingleChoiceElement',
                     'Integer', 'Password', 'SingleChoice', 'SingleChoiceElement', 'String'):
            namespace[name] = lambda **kwargs: types.SimpleNamespace(**kwargs)
        namespace['ListExtended'] = make_dataclass('ListExtended',
            ['title', 'element_template', 'prefill', 'help_text'], kw_only=True)
        for version, extra in (('2.4', []), ('2.5', ['default_checked'])):
            with self.subTest(version=version):
                namespace['DictionaryExtended'] = make_dataclass('DictionaryExtended',
                    ['elements', 'migrate', *extra], kw_only=True)
                exec(compile(ast.Module(body=definitions, type_ignores=[]), '<rule forms>', 'exec'), namespace)
                form = namespace['parameter_form']()
                auth = form.elements['authentication'].parameter_form
                self.assertTrue(form.elements['authentication'].required)
                self.assertTrue(auth.elements[0].parameter_form.elements['user'].required)
                self.assertTrue(auth.elements[0].parameter_form.elements['password'].required)
                self.assertNotIn('user', form.elements)
                self.assertNotIn('password', form.elements)
                self.assertEqual([(entry.name, entry.title) for entry in auth.elements],
                                 [('password', 'Admin user'), ('token', 'API user')])
                self.assertEqual(auth.prefill.value, 'password')
                option = form.elements['exclude_adoms']
                self.assertFalse(option.required)
                self.assertEqual(option.parameter_form.prefill.value, expected)
                if version == '2.4':
                    self.assertEqual(namespace['_new_rule_defaults'](), {})
                    self.assertFalse(hasattr(form, 'prefill'))
                    self.assertFalse(hasattr(form, 'default_checked'))
                else:
                    self.assertEqual(form.default_checked, ['exclude_adoms'])
                for saved in ({'user': 'monitoring'}, {'exclude_adoms': []},
                              {'exclude_adoms': ['custom-adom']}):
                    original = copy.deepcopy(saved)
                    self.assertEqual(form.migrate(saved), original)
                    self.assertEqual(saved, original)
                option.parameter_form.prefill.value.clear()
                self.assertEqual(namespace['parameter_form']().elements[
                    'exclude_adoms'].parameter_form.prefill.value, expected)

    def test_split_plugin_registrations(self):
        """
        Verify that all check plugins and the shared parser register exactly once.

        Input:
            None.

        Output:
            None. Verifies distinct registrations for the system overview, device groups, per-ADOM devices and connectors.

        """
        expected = {
            'fortimanager_interfaces', 'fortimanager_api', 'fortimanager_system', 'fortimanager_license',
            'fortimanager_system_info',
            'fortimanager_device_groups', 'fortimanager_adoms', 'fortimanager_support', 'fortimanager_sase',
            'fortimanager_resources',
        }
        registrations = [
            (module, plugin)
            for module in CHECK_MODULES
            for name, plugin in vars(module).items()
            if name.startswith('check_plugin_')
        ]
        self.assertCountEqual([plugin.name for _, plugin in registrations], expected)
        for module, plugin in registrations:
            self.assertEqual(plugin.sections, ['fortimanager'])
            self.assertEqual(plugin.check_function.__module__, module.__name__)
            self.assertTrue(callable(plugin.discovery_function))
        sections = [
            section
            for module in CHECK_MODULES
            for name, section in vars(module).items()
            if name.startswith('agent_section_')
        ]
        self.assertEqual([section.name for section in sections], ['fortimanager'])
        self.assertIs(sections[0].parse_function, api_checks.parse_fortimanager)

    def test_precompiled_legacy_imports(self):
        """
        Run imports using the module path retained by previously compiled checks.

        Input:
            A compiled import statement using the historical FortiManager module.

        Output:
            None; assertions verify parser, callback and plugin object identity.
        """
        program = compile(
            'from cmk_addons.plugins.fortimanager.agent_based.fortimanager import '
            'parse_fortimanager, check_api, check_plugin_fortimanager_api, '
            'agent_section_fortimanager',
            '<previously compiled FortiManager check>', 'exec',
        )
        namespace = {}
        exec(program, namespace)
        self.assertIs(namespace['parse_fortimanager'], api_checks.parse_fortimanager)
        self.assertIs(namespace['check_plugin_fortimanager_api'],
                      api_checks.check_plugin_fortimanager_api)
        self.assertIs(namespace['agent_section_fortimanager'], api_checks.agent_section_fortimanager)
        data = namespace['parse_fortimanager']([[json.dumps({'api': {'errors': []}})]])
        self.assertEqual(states(list(namespace['check_api'](data))), [check_types.State.OK])

    def test_legacy_exports_preserve_identity_without_registration_duplicates(self):
        """
        Verify historical exports without exposing duplicate plugin registrations.

        Input:
            Feature modules and the legacy compatibility module.

        Output:
            None; assertions fail for broken exports or duplicate registrations.
        """
        for module in (*CHECK_MODULES, common):
            if module is legacy_checks:
                continue
            for name, value in vars(module).items():
                if name.startswith(('check_plugin_', 'agent_section_')) or (
                    callable(value) and getattr(value, '__module__', '').startswith(
                        'cmk_addons.plugins.fortimanager.'
                    )
                ) or name == 'SYSTEM_FIELDS':
                    with self.subTest(name=name):
                        self.assertIs(getattr(legacy_checks, name), value)
        for name in set(vars(legacy_checks)) | set(dir(legacy_checks)):
            self.assertFalse(name.startswith(('check_plugin_', 'agent_section_')))
        with self.assertRaises(AttributeError):
            getattr(legacy_checks, 'unknown_legacy_attribute')


class GraphTests(unittest.TestCase):
    """
    Check graph applicability against the metrics emitted by services.

    AST validation avoids replacing the graph API with a permissive mock.
    Loading in a real Checkmk site still requires an installation check.

    Input:
        Test method selected by the unittest runner.

    Output:
        GraphTests instance.
    """
    def graphs(self, family=FAMILY):
        """
        Read graph registrations directly from their Python syntax tree.

        Input:
            family: Plugin family directory containing graph definitions.

        Output:
            Graph declarations extracted without importing the Checkmk graphing API.
        """
        tree = ast.parse((family / 'graphing' / (family.name + '.py')).read_text())
        graphs = {}
        for node in tree.body:
            if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
                continue
            if not isinstance(node.value.func, ast.Name) or node.value.func.id != 'Graph':
                continue
            self.assertTrue(node.targets[0].id.startswith('graph_'))
            args = {kw.arg: kw.value for kw in node.value.keywords}
            name = ast.literal_eval(args['name'])
            self.assertNotIn(name, graphs)
            graphs[name] = {key: set(ast.literal_eval(args[key])) if key in args else set()
                            for key in ('simple_lines', 'compound_lines', 'optional', 'conflicting')}
        return graphs

    def test_graphs_cover_service_metrics_and_partial_resources(self):
        """
        Verify graphs cover service metrics and partial resources.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        graphs = self.graphs()
        metric_tree = ast.parse((FAMILY / 'graphing' / (FAMILY.name + '.py')).read_text())
        metrics = set()
        for node in ast.walk(metric_tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'Metric':
                metrics.add(next(ast.literal_eval(kw.value) for kw in node.keywords if kw.arg == 'name'))
        # License counts are emitted together. Other measurements need graphs
        # even when a neighbouring resource measurement is missing/invalid.
        cases = [{'used_devices', 'licensed_devices', 'free_devices', 'utilization_percent'}]
        cases += [{name} for name in metrics - {'used_devices', 'licensed_devices', 'free_devices'}]
        cases += [{'devices', 'vdoms'}] if FAMILY.name == 'fortianalyzer' else [{'devices'}]
        for emitted in cases:
            with self.subTest(emitted=emitted):
                applicable = [g for g in graphs.values()
                              if not g['conflicting'] & emitted
                              and (g['simple_lines'] | g['compound_lines']) - g['optional'] <= emitted]
                covered = set().union(*(g['simple_lines'] | g['compound_lines'] for g in applicable))
                self.assertTrue(emitted <= covered, emitted - covered)

    def test_graph_and_metric_definition_names_are_unique(self):
        """
        Verify local names and, when available, FortiAnalyzer names are unique.

        Input:
            Test fixtures and mocks defined by this test case.

        Output:
            None; assertions fail if the expected behavior is not met.
        """
        names = {'Graph': set(), 'Metric': set(), 'Perfometer': set()}
        paths = [FAMILY / 'graphing' / 'fortimanager.py']
        analyzer = (ROOT.parent / 'check_fortianalyzer' / 'cmk_addons_plugins'
                    / 'fortianalyzer' / 'graphing' / 'fortianalyzer.py')
        if analyzer.is_file():
            paths.append(analyzer)
        for path in paths:
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in names:
                    name = next(ast.literal_eval(kw.value) for kw in node.keywords if kw.arg == 'name')
                    self.assertNotIn(name, names[node.func.id])
                    names[node.func.id].add(name)


class InventoryTests(unittest.TestCase):
    """
    Verify inventory hierarchy and device identity across ADOMs.

    Input:
        The test method selected by the unittest runner.

    Output:
        An InventoryTests instance for the selected test.
    """
    def test_sase_connections_per_adom(self):
        """
        Check independent connector states for ADOMs with identical connector names.

        Input:
            None.

        Output:
            None. Verifies discovery, state changes and independence from SPA hub data.

        """
        responses = {'/dvmdb/adom': [{'name': 'root', 'oid': 3}, {'name': 'branch'}, {'name': 'empty'}],
                     '/dvmdb/adom/root/device': [],
                     '/dvmdb/adom/branch/device': [{'name': 'same', 'os_type': 29, 'conn_status': 'down'}],
                     '/pm/config/adom/branch/obj/fmg/sase-manager/status': {'spa-hubs': 5}}
        device = {'name': 'same', 'os_type': 29, 'conn': {'status': 1}, 'connection': {'conn': 1}}
        responses['/gui/adoms/3/devices/items'] = {'byId': {'186': device}}
        data = section(FakeClient(responses))
        self.assertEqual([s.item for s in adoms_checks.discover_sase(data)], ['branch', 'root'])
        for item, state, summary in [('root', check_types.State.OK, 'Connection: Up'),
                                     ('branch', check_types.State.CRIT, 'Connection: Down')]:
            result, = adoms_checks.check_sase(item, data)
            self.assertEqual((result.state, result.summary), (state, summary))
        for status, expected in [(2, check_types.State.CRIT), ('up', check_types.State.OK),
                                 (0, check_types.State.UNKNOWN), (True, check_types.State.UNKNOWN),
                                 (None, check_types.State.UNKNOWN)]:
            device['conn']['status'] = device['connection']['conn'] = status
            result, = adoms_checks.check_sase('root', section(FakeClient(responses)))
            self.assertEqual(result.state, expected)
        device['conn']['status'], device['connection']['conn'] = 1, 2
        result, = adoms_checks.check_sase('root', section(FakeClient(responses)))
        self.assertEqual(result.state, check_types.State.UNKNOWN)
        responses['/gui/adoms/3/devices/items'] = 'timeout'
        result, = adoms_checks.check_sase('root', section(FakeClient(responses)))
        self.assertEqual(result.state, check_types.State.UNKNOWN)

    def test_sase_inventory(self):
        """
        Verify connector discovery, scoped status data and partial inventory.

        Input:
            None.

        Output:
            None. Checks the inventory path, the six retained fields and fallback after a status error.

        """
        name = 'Connector_to_FortiSASE'
        gui = '/gui/adoms/3/devices/items'
        status = '/pm/config/adom/root/obj/fmg/sase-manager/status'
        responses = {
            '/dvmdb/adom': [{'name': 'root', 'oid': 3}],
            '/dvmdb/adom/root/device': [{'name': name}],
            gui: {'allIds': ['186'], 'byId': {'186': {
                'name': name, 'os_type': 29, 'platform_str': 'FortiSASE-Generic',
                'firmware': 'FortiSASE 7.4.13,build6958 (GA)', 'vdoms': [{'name': 'root'}]}}},
            status: {'sase-version': '26.4.1', 'forticlient-ver': '7.4.9', 'ems-serial': 'TEST',
                     'forticloud-id': 123, 'license-type': 0, 'spa-hubs': 1, 'oid': 42},
        }
        client = FakeClient(responses)
        row, = inventory_checks.inventory_fortimanager(section(client))
        self.assertEqual(row.path, ['software', 'applications', 'fortimanager', 'root', 'FortiSASE', name])
        self.assertEqual(row.inventory_attributes, {
            'firmware': 'FortiSASE 7.4.13,build6958 (GA)',
            'sase_version': '26.4.1', 'forticlient_version': '7.4.9', 'ems_serial': 'TEST',
            'forticloud_id': '123', 'spa_hubs': '1'})
        self.assertIn((status, {'scope': {'name': name, 'vdom': 'root'}}), client.calls)
        responses[status] = 'denied'
        partial, = inventory_checks.inventory_fortimanager(section(FakeClient(responses)))
        self.assertEqual(set(partial.inventory_attributes), {'firmware'})

    def test_sase_token_inventory(self):
        """
        Discover a connector through DVMDB without a GUI session.

        Input:
            None.

        Output:
            None. Checks that the agent uses the device VDOM and avoids GUI calls.

        """
        status = '/pm/config/adom/branch/obj/fmg/sase-manager/status'
        client = FakeClient({
            '/dvmdb/adom': [{'name': 'branch', 'oid': 7}],
            '/dvmdb/adom/branch/device': [{'name': 'sase', 'os_type': 29, 'vdom': [{'name': 'edge'}]}],
            status: {'spa-hubs': 0},
        })
        client.api_token = 'test'
        row, = inventory_checks.inventory_fortimanager(section(client))
        self.assertEqual(row.path[-3:], ['branch', 'FortiSASE', 'sase'])
        self.assertEqual(row.inventory_attributes, {'spa_hubs': '0'})
        self.assertIn((status, {'scope': {'name': 'sase', 'vdom': 'edge'}}), client.calls)

    def test_inventory_keeps_adom_parent_and_distinct_serials(self):
        """
        Keep devices with different serial numbers distinct under their parent ADOM.

        Input:
            ADOM device records with distinct serial numbers and cluster members.

        Output:
            Inventory preserves parent associations and device identities.
        """
        client = FakeClient({
            '/dvmdb/adom': [{'name': 'root'}],
            '/dvmdb/adom/root/device': [{'name': 'gate', 'sn': 'FG1', 'ip': '192.0.2.1',
                                         'os_ver': '7.6', 'patch': 4,
                                         'ha_slave': [{'name': 'secondary', 'sn': 'FG2'}]}],
            '/pm/config/adom/root/obj/wireless-controller/wtp': [
                {'name': 'ap', 'wtp-id': 'AP1', 'scope member': [{'name': 'gate', 'vdom': 'root'}],
                 'password': 'must-not-leak'}],
            '/pm/config/adom/root/obj/fsp/managed-switch': [
                {'name': 'switch', 'switch-id': 'SW1', 'scope member': [{'name': 'gate'}]}],
        })
        section_data = section(client)
        self.assertNotIn('must-not-leak', json.dumps(section_data))
        rows = list(inventory_checks.inventory_fortimanager(section_data))
        self.assertEqual(rows[0].path[-2:], ['root', 'gate'])
        self.assertEqual(rows[0].inventory_attributes['version'], '7.6.4')
        self.assertEqual({row.path[-1] for row in rows[1:]},
                         {'cluster_members', 'fortiap', 'fortiswitch'})
        self.assertTrue(all(row.path[-2] == 'gate' for row in rows[1:]))
    def test_fortiextender_uses_alias_and_decodes_controller_firmware(self):
        """
        Verify the FortiExtender alias and decoded controller firmware version.

        Input:
            Extender aliases and encoded controller firmware records.

        Output:
            Inventory selects the alias and decodes available extender firmware.
        """
        client = FakeClient({
            '/dvmdb/adom': [{'name': 'root'}],
            '/dvmdb/adom/root/device': [{'name': 'gate', 'hostname': 'gate'}],
            '/pm/config/adom/root/obj/extension-controller/extender': [
                {'name': 'FX001', 'ext-name': 'branch-fex', 'id': 'FXE11FEXAMPLE1', 'build': 567,
                 'scope member': [{'name': 'gate', 'vdom': 'root'}]},
                {'name': 'FX002', 'id': 'FEX456', 'scope member': [{'name': 'gate'}]},
                {'name': 'FX003', 'id': 'FEX789', 'scope member': [{'name': 'gate'}]},
            ],
            '/pm/config/adom/root/_controller/status/fex': [
                {'type': 'fex', 'sn': 'FXE11FEXAMPLE1', 'dev': 'gate',
                 'data': '{"system":{"ip_address":"192.0.2.3"}}',
                 'version': '{"fex":"FXTE11F-v7.6.7-build567","fem":"FEM-22.2.2"}'},
                {'type': 'fex', 'sn': 'FEX456', 'dev': 'gate',
                 'version': '{"fex":"unknow","fem":"unknow"}',
                 'data': '{"system":{"sw_version":"FXTE11F-v7.6.6-build500"}}'},
                {'type': 'fex', 'sn': 'FEX789', 'dev': 'gate',
                 'version': '{"fex":"unknow","fem":"unknow"}'},
            ],
        })
        rows = list(inventory_checks.inventory_fortimanager(section(client)))
        self.assertEqual(rows[0].inventory_attributes, {'name': 'gate'})
        self.assertEqual(rows[1].path[-2:], ['gate', 'fortiextender'])
        self.assertEqual(rows[1].key_columns, {'name': 'branch-fex'})
        self.assertEqual(rows[1].inventory_columns, {
            'ip_address': '192.0.2.3', 'model': 'FortiExtender-101F-EA',
            'serial_number': 'FXE11FEXAMPLE1', 'version': 'FXTE11F-v7.6.7-build567',
        })
        self.assertEqual(rows[2].key_columns, {'name': 'FX002'})
        self.assertEqual(rows[2].inventory_columns['version'], 'FXTE11F-v7.6.6-build500')
        self.assertNotIn('model', rows[2].inventory_columns)
        self.assertNotIn('version', rows[3].inventory_columns)

    def test_inventory_uses_gui_platform_catalog(self):
        """
        Resolve inventory platform names using the GUI catalog.

        Input:
            Device records and a GUI platform catalog.

        Output:
            Inventory resolves the corresponding model names.
        """
        client = FakeClient({
            '/dvmdb/adom': [{'name': 'root'}],
            '/dvmdb/adom/root/device': [{'name': 'gate'}],
            '/pm/config/adom/root/obj/extension-controller/extender': [
                {'name': 'fex', 'id': 'FXA11FEXAMPLE1'}],
            '/pm/config/adom/root/obj/wireless-controller/wtp': [
                {'name': 'ap', 'wtp-id': 'F231FLEXAMPLE1'}],
            '/gui/device/platforms': [
                {'name': 'FortiExtender', 'platforms': [
                    {'abbrev': 'FXA11F', 'platform_str': 'FortiExtender-101F-AM'}]},
                {'name': 'FortiAP', 'platforms': [
                    {'abbrev': 'F231F', 'platform_str': 'FortiAP-231F'},
                    {'abbrev': 'F231FL', 'platform_str': 'FortiAP-231FL'}]},
            ],
        })
        rows = list(inventory_checks.inventory_fortimanager(section(client)))
        self.assertEqual({row.path[-1]: row.inventory_columns['model'] for row in rows[1:]}, {
            'fortiap': 'FortiAP-231FL', 'fortiextender': 'FortiExtender-101F-AM',
        })
        self.assertEqual(client.calls.count(('/gui/device/platforms', {'gui': True})), 1)

    def test_missing_scope_is_unassigned_and_failed_query_is_preserved(self):
        """
        Distinguish an unassigned scope from a failed inventory query.

        Input:
            Missing scope information and failed inventory requests.

        Output:
            Unassigned devices remain distinguishable from query errors.
        """
        client = FakeClient({
            '/dvmdb/adom': [{'name': 'root'}], '/dvmdb/adom/root/device': [],
            '/pm/config/adom/root/obj/wireless-controller/wtp': [{'wtp-id': 'AP1'}],
            '/pm/config/adom/root/obj/fsp/managed-switch': 'denied',
        })
        data = section(client)
        self.assertEqual(data['inventory']['root']['access']['fortiswitch'], {'error': 'denied'})
        rows = list(inventory_checks.inventory_fortimanager(data))
        self.assertEqual(rows[0].path[-2:], ['unassigned', 'fortiap'])


class InventoryStatusTests(unittest.TestCase):
    """
    Check how controller status augments switch inventory.

    Input:
        The test method selected by the unittest runner.

    Output:
        An InventoryStatusTests instance for the selected test.
    """
    def test_switch_identifier_is_not_serial_and_status_enriches(self):
        """
        Use controller status to enrich the switch record without treating its ID as a serial.

        Input:
            Switch configuration and controller status records.

        Output:
            Status enriches inventory without treating the switch ID as a serial.
        """
        records = [agent.inventory_access({'switch-id': 'CH-SWI-001', 'platform': 'FortiSwitch-148F-POE',
                                           'scope member': [{'name': 'gate'}]}, 'fortiswitch')]
        agent.merge_inventory_status(records, [{'sn': 'S148REAL00000001', 'dev': 'gate',
            'data': json.dumps({'switch_id': 'CH-SWI-001', 'name': 'CH-SWI-001',
                                'ip_address': '192.0.2.5', 'version': '7.4.5'})}], 'fortiswitch')
        self.assertEqual(len(records), 1)
        rows = list(inventory_checks.inventory_fortimanager(
            {'inventory': {'root': {'devices': [], 'access': {'fortiswitch': records}}}}))
        self.assertEqual(rows[0].inventory_columns['serial_number'], 'S148REAL00000001')
        self.assertEqual(rows[0].key_columns['name'], 'CH-SWI-001')
        self.assertEqual(rows[0].inventory_columns['ip_address'], '192.0.2.5')
        self.assertEqual(rows[0].inventory_columns['version'], '7.4.5')

    def test_switch_without_serial_never_labels_name_as_serial(self):
        """
        Leave the serial number absent when only the switch name is known.

        Input:
            A switch with a name but no serial number.

        Output:
            The inventory omits the serial number.
        """
        item = agent.inventory_access({'switch-id': 'CH-SWI-001'}, 'fortiswitch')
        rows = list(inventory_checks.inventory_fortimanager(
            {'inventory': {'root': {'devices': [], 'access': {'fortiswitch': [item]}}}}))
        self.assertEqual(rows[0].key_columns['name'], 'CH-SWI-001')
        self.assertNotIn('serial_number', rows[0].inventory_columns)



class InventoryModelTests(unittest.TestCase):
    """
    Verify model names resolved from the FortiManager platform catalog.

    Input:
        The test method selected by the unittest runner.

    Output:
        An InventoryModelTests instance for the selected test.
    """
    def test_fortiap_platform_type_uses_fortimanager_lookup(self):
        """
        Resolve the FortiAP model through the FortiManager platform lookup.

        Input:
            An access point platform type and its FortiManager lookup table.

        Output:
            The inventory displays the resolved FortiAP model.
        """
        client = FakeClient({
            '/dvmdb/adom': [{'name': 'root'}], '/dvmdb/adom/root/device': [],
            '/pm/config/adom/root/obj/wireless-controller/wtp': [
                {'name': 'ap', 'wtp-id': 'AP1', '_platform-type': 67}],
            '/pm/config/adom/root/_data/attropts/wireless-controller/wtp-profile/platform/type': [
                {'name': '433F', 'val': 67}],
        })
        data = section(client)
        rows = list(inventory_checks.inventory_fortimanager(data))
        self.assertEqual(rows[0].inventory_columns['model'], 'FortiAP-433F')
        self.assertNotIn('device_id', rows[0].key_columns)


class ObservedControllerStatusTests(unittest.TestCase):
    """
    Check the controller response formats observed for switches and access points.

    Input:
        The test method selected by the unittest runner.

    Output:
        An ObservedControllerStatusTests instance for the selected test.
    """
    def test_switch_status_fields(self):
        """
        Map switch controller status fields to the inventory record.

        Input:
            A switch controller status payload.

        Output:
            The parser extracts the expected switch fields.
        """
        status = {'type': 'fsw', 'sn': 'S148EXAMPLE', 'dev': 'gate',
                  'connecting_from': '192.0.2.20', 'version': 'S148FP-v8.0.1-build069',
                  'data': json.dumps({'switch-id': 'switch', 'serial': 'S148EXAMPLE',
                                      'os_version': 'S148FP-v8.0.1-build069',
                                      'connecting_from': '192.0.2.20'})}
        data = agent.inventory_status(status)
        self.assertEqual(data['ip'], '192.0.2.20')
        self.assertEqual(data['version'], 'S148FP-v8.0.1-build069')
        self.assertEqual(data['switch-id'], 'switch')

    def test_fortiap_status_fields(self):
        """
        Map access point controller status fields to the inventory record.

        Input:
            An access point controller status payload.

        Output:
            The parser extracts the expected access point fields.
        """
        status = {'type': 'fap', 'sn': 'FP231EXAMPLE', 'dev': 'gate',
                  'data': json.dumps({'wtp_id': 'FP231EXAMPLE', 'name': 'ap',
                                      'software_version': 'FP231F-v7.6.5-build1105',
                                      'connecting_from': '192.0.2.10'})}
        data = agent.inventory_status(status)
        self.assertEqual(data['ip'], '192.0.2.10')
        self.assertEqual(data['version'], 'FP231F-v7.6.5-build1105')
        self.assertEqual(data['platform'], 'FP231F')
        rows = list(inventory_checks.inventory_fortimanager(
            {'inventory': {'root': {'access': {'fortiap': [data]}}}}))
        self.assertEqual(rows[0].inventory_columns['model'], 'FortiAP-231F')

    def test_statusless_response_is_limited_to_matching_controller_url(self):
        """
        Accept a response without status only for the matching controller URL.

        Input:
            Statusless responses for matching and unrelated controller URLs.

        Output:
            Only the matching controller URL accepts the response.
        """
        client = agent.Client('example.org', api_token='token')
        client.opener = types.SimpleNamespace(open=lambda request, timeout: io.BytesIO(json.dumps(
            {'result': [{'url': '/pm/config/adom/root/_controller/status/fsw', 'data': []}]}).encode()))
        self.assertEqual(client.call('/pm/config/adom/root/_controller/status/fsw'), [])
        with self.assertRaises(agent.APIError):
            client.call('/sys/status')


if __name__ == '__main__':
    unittest.main()
