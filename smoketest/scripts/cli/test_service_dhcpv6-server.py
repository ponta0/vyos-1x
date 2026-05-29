#!/usr/bin/env python3
#
# Copyright VyOS maintainers and contributors <maintainers@vyos.io>
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License version 2 or later as
# published by the Free Software Foundation.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

import unittest

from json import loads

from base_vyostest_shim import VyOSUnitTestSHIM

from vyos.configsession import ConfigSessionError
from vyos.template import inc_ip
from vyos.utils.process import process_named_running
from vyos.utils.file import read_file

PROCESS_NAME = 'kea-dhcp6'
KEA6_CONF = '/var/run/kea/kea-dhcp6.conf'
base_path = ['service', 'dhcpv6-server']

subnet = '2001:db8:f00::/64'
dns_1 = '2001:db8::1'
dns_2 = '2001:db8::2'
domain = 'vyos.net'
nis_servers = ['2001:db8:ffff::1', '2001:db8:ffff::2']
interface = 'eth0'
interface_addr = inc_ip(subnet, 1) + '/64'


class TestServiceDHCPv6Server(VyOSUnitTestSHIM.TestCase):
    @classmethod
    def setUpClass(cls):
        super(TestServiceDHCPv6Server, cls).setUpClass()
        # Clear out current configuration to allow running this test on a live system
        cls.cli_delete(cls, base_path)
        cls.cli_set(
            cls, ['interfaces', 'ethernet', interface, 'address', interface_addr]
        )

    @classmethod
    def tearDownClass(cls):
        cls.cli_delete(
            cls, ['interfaces', 'ethernet', interface, 'address', interface_addr]
        )
        cls.cli_commit(cls)

        super(TestServiceDHCPv6Server, cls).tearDownClass()

    def tearDown(self):
        self.cli_delete(base_path)
        self.cli_commit()
        # always forward to base class
        super().tearDown()

    def walk_path(self, obj, path):
        current = obj

        for i, key in enumerate(path):
            if isinstance(key, str):
                self.assertTrue(isinstance(current, dict), msg=f'Failed path: {path}')
                self.assertTrue(key in current, msg=f'Failed path: {path}')
            elif isinstance(key, int):
                self.assertTrue(isinstance(current, list), msg=f'Failed path: {path}')
                self.assertTrue(0 <= key < len(current), msg=f'Failed path: {path}')
            else:
                assert False, 'Invalid type'

            current = current[key]

        return current

    def verify_config_object(self, obj, path, value):
        base_obj = self.walk_path(obj, path)
        self.assertTrue(isinstance(base_obj, list))
        self.assertTrue(any(True for v in base_obj if v == value))

    def verify_config_value(self, obj, path, key, value):
        base_obj = self.walk_path(obj, path)
        if isinstance(base_obj, list):
            self.assertTrue(any(True for v in base_obj if key in v and v[key] == value))
        elif isinstance(base_obj, dict):
            self.assertTrue(key in base_obj)
            self.assertEqual(base_obj[key], value)

    def test_single_pool(self):
        shared_net_name = 'SMOKE-1'
        search_domains = ['foo.vyos.net', 'bar.vyos.net']
        lease_time = '1200'
        max_lease_time = '72000'
        min_lease_time = '600'
        preference = '10'
        sip_server = 'sip.vyos.net'
        sntp_server = inc_ip(subnet, 100)
        range_start = inc_ip(subnet, 256)  # ::100
        range_stop = inc_ip(subnet, 65535)  # ::ffff

        pool = base_path + ['shared-network-name', shared_net_name, 'subnet', subnet]
        mapping = pool + ['static-mapping']
        conf_path = ['Dhcp6', 'shared-networks']

        self.cli_set(base_path + ['preference', preference])
        self.cli_set(pool + ['interface', interface])
        self.cli_set(pool + ['subnet-id', '1'])
        # we use the first subnet IP address as default gateway
        self.cli_set(pool + ['lease-time', 'default', lease_time])
        self.cli_set(pool + ['lease-time', 'maximum', max_lease_time])
        self.cli_set(pool + ['lease-time', 'minimum', min_lease_time])
        self.cli_set(pool + ['option', 'capwap-controller', dns_1])
        self.cli_set(pool + ['option', 'name-server', dns_1])
        self.cli_set(pool + ['option', 'name-server', dns_2])
        self.cli_set(pool + ['option', 'name-server', dns_2])
        self.cli_set(pool + ['option', 'nis-domain', domain])
        self.cli_set(pool + ['option', 'nisplus-domain', domain])
        self.cli_set(pool + ['option', 'sip-server', sip_server])
        self.cli_set(pool + ['option', 'sntp-server', sntp_server])
        self.cli_set(pool + ['range', '1', 'start', range_start])
        self.cli_set(pool + ['range', '1', 'stop', range_stop])

        self.cli_set(pool + ['option', 'time-zone', 'Europe/London'])

        for server in nis_servers:
            self.cli_set(pool + ['option', 'nis-server', server])
            self.cli_set(pool + ['option', 'nisplus-server', server])

        for search in search_domains:
            self.cli_set(pool + ['option', 'domain-search', search])

        for client_suffix in range(1, 4):
            duid = f'00:01:00:01:12:34:56:78:aa:bb:cc:dd:ee:{client_suffix:02}'
            ip1 = inc_ip(subnet, client_suffix * 2 - 1)
            ip2 = inc_ip(subnet, client_suffix * 2)
            prefix1 = inc_ip(subnet, (client_suffix * 2 - 1) << 64) + '/64'
            prefix2 = inc_ip(subnet, (client_suffix * 2) << 64) + '/64'

            self.cli_set(mapping + [f'client{client_suffix}', 'duid', duid])
            self.cli_set(mapping + [f'client{client_suffix}', 'ipv6-address', ip1])
            self.cli_set(mapping + [f'client{client_suffix}', 'ipv6-address', ip2])
            self.cli_set(mapping + [f'client{client_suffix}', 'ipv6-prefix', prefix1])
            self.cli_set(mapping + [f'client{client_suffix}', 'ipv6-prefix', prefix2])

        # cannot have both mac-address and duid set
        with self.assertRaises(ConfigSessionError):
            self.cli_set(mapping + ['client1', 'mac', '00:50:00:00:00:11'])
            self.cli_commit()
        self.cli_delete(mapping + ['client1', 'mac'])

        # commit changes
        self.cli_commit()

        config = read_file(KEA6_CONF)
        obj = loads(config)

        self.verify_config_value(obj, conf_path, 'name', shared_net_name)
        self.verify_config_value(obj, conf_path + [0, 'subnet6'], 'subnet', subnet)
        self.verify_config_value(
            obj, conf_path + [0, 'subnet6'], 'interface', interface
        )
        self.verify_config_value(obj, conf_path + [0, 'subnet6'], 'id', 1)
        self.verify_config_value(
            obj,
            conf_path + [0, 'subnet6'],
            'valid-lifetime',
            int(lease_time),
        )
        self.verify_config_value(
            obj,
            conf_path + [0, 'subnet6'],
            'min-valid-lifetime',
            int(min_lease_time),
        )
        self.verify_config_value(
            obj,
            conf_path + [0, 'subnet6'],
            'max-valid-lifetime',
            int(max_lease_time),
        )

        # Verify options
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'capwap-ac-v6', 'data': dns_1},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'dns-servers', 'data': f'{dns_1}, {dns_2}'},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'domain-search', 'data': ', '.join(search_domains)},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'nis-domain-name', 'data': domain},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'nis-servers', 'data': ', '.join(nis_servers)},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'nisp-domain-name', 'data': domain},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'nisp-servers', 'data': ', '.join(nis_servers)},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'sntp-servers', 'data': sntp_server},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'sip-server-dns', 'data': sip_server},
        )

        # Time zone
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'new-posix-timezone', 'data': 'GMT0BST\\,M3.5.0/1\\,M10.5.0'},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'new-tzdb-timezone', 'data': 'Europe/London'},
        )

        # Verify pools
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'pools'],
            {'pool': f'{range_start} - {range_stop}'},
        )

        for client_suffix in range(1, 4):
            duid = f'00:01:00:01:12:34:56:78:aa:bb:cc:dd:ee:{client_suffix:02}'
            ip1 = inc_ip(subnet, client_suffix * 2 - 1)
            ip2 = inc_ip(subnet, client_suffix * 2)
            prefix1 = inc_ip(subnet, (client_suffix * 2 - 1) << 64) + '/64'
            prefix2 = inc_ip(subnet, (client_suffix * 2) << 64) + '/64'

            self.verify_config_object(
                obj,
                conf_path + [0, 'subnet6', 0, 'reservations'],
                {
                    'hostname': f'client{client_suffix}',
                    'duid': duid,
                    'ip-addresses': [ip1, ip2],
                    'prefixes': [prefix1, prefix2],
                },
            )

        # Check for running process
        self.assertTrue(process_named_running(PROCESS_NAME))

    def test_prefix_delegation(self):
        shared_net_name = 'SMOKE-2'
        range_start = inc_ip(subnet, 256)  # ::100
        range_stop = inc_ip(subnet, 65535)  # ::ffff
        delegate_start = '2001:db8:ee::'
        delegate_len = '64'
        bad_prefix_len = '32'
        prefix_len = '56'
        exclude_len = '66'

        pool = base_path + ['shared-network-name', shared_net_name, 'subnet', subnet]
        pd_mapping = pool + ['prefix-delegation']
        pd_mapping_prefix = pd_mapping + ['prefix', delegate_start]
        conf_path = ['Dhcp6', 'shared-networks']

        self.cli_set(pool + ['subnet-id', '1'])
        self.cli_set(pool + ['range', '1', 'start', range_start])
        self.cli_set(pool + ['range', '1', 'stop', range_stop])
        self.cli_set(pd_mapping_prefix + ['delegated-length', delegate_len])
        self.cli_set(pd_mapping_prefix + ['prefix-length', bad_prefix_len])
        self.cli_set(pd_mapping_prefix + ['excluded-prefix', delegate_start])
        self.cli_set(pd_mapping_prefix + ['excluded-prefix-length', exclude_len])

        # commit changes
        with self.assertRaises(ConfigSessionError):
            self.cli_commit()

        self.cli_set(pd_mapping_prefix + ['prefix-length', prefix_len])
        self.cli_commit()

        config = read_file(KEA6_CONF)
        obj = loads(config)

        self.verify_config_value(obj, conf_path, 'name', shared_net_name)
        self.verify_config_value(obj, conf_path + [0, 'subnet6'], 'subnet', subnet)

        # Verify pools
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'pools'],
            {'pool': f'{range_start} - {range_stop}'},
        )

        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'pd-pools'],
            {
                'prefix': delegate_start,
                'prefix-len': int(prefix_len),
                'delegated-len': int(delegate_len),
                'excluded-prefix': delegate_start,
                'excluded-prefix-len': int(exclude_len),
            },
        )

        # Check for running process
        self.assertTrue(process_named_running(PROCESS_NAME))

    def test_global_nameserver(self):
        shared_net_name = 'SMOKE-3'
        ns_global_1 = '2001:db8::1111'
        ns_global_2 = '2001:db8::2222'

        pool = base_path + ['shared-network-name', shared_net_name, 'subnet', subnet]
        conf_path = ['Dhcp6', 'shared-networks']

        self.cli_set(base_path + ['global-parameters', 'name-server', ns_global_1])
        self.cli_set(base_path + ['global-parameters', 'name-server', ns_global_2])
        self.cli_set(pool + ['subnet-id', '1'])

        # commit changes
        self.cli_commit()

        config = read_file(KEA6_CONF)
        obj = loads(config)

        self.verify_config_value(obj, conf_path, 'name', shared_net_name)
        self.verify_config_value(obj, conf_path + [0, 'subnet6'], 'subnet', subnet)
        self.verify_config_value(obj, conf_path + [0, 'subnet6'], 'id', 1)

        self.verify_config_object(
            obj,
            ['Dhcp6', 'option-data'],
            {
                'name': 'dns-servers',
                'code': 23,
                'space': 'dhcp6',
                'csv-format': True,
                'data': f'{ns_global_1}, {ns_global_2}',
            },
        )

        # Check for running process
        self.assertTrue(process_named_running(PROCESS_NAME))

    def test_custom_vendor_options(self):
        shared_net_name = 'SMOKE-4'
        pool = base_path + ['shared-network-name', shared_net_name, 'subnet', subnet]
        vendor_option = pool + ['option', 'vendor-option']
        custom = vendor_option + ['custom', '210', 'sub-option']
        conf_path = ['Dhcp6', 'shared-networks']

        self.cli_set(pool + ['subnet-id', '1'])
        self.cli_set(vendor_option + ['cisco', 'tftp-server', dns_1])

        self.cli_set(custom + ['201', 'type', 'binary'])
        self.cli_set(custom + ['201', 'value', '01020304'])
        self.cli_set(custom + ['201', 'always-send'])
        self.cli_set(custom + ['202', 'type', 'string'])
        self.cli_set(custom + ['202', 'value', 'example-string'])
        self.cli_set(custom + ['202', 'always-send'])
        self.cli_set(custom + ['204', 'type', 'fqdn'])
        self.cli_set(custom + ['204', 'value', 'vendor.example'])
        self.cli_set(custom + ['204', 'always-send'])
        self.cli_set(custom + ['210', 'type', 'fqdn'])
        self.cli_set(custom + ['210', 'value', 'service.vendor.example'])
        self.cli_set(custom + ['210', 'always-send'])

        self.cli_commit()

        config = read_file(KEA6_CONF)
        obj = loads(config)

        self.verify_config_object(
            obj,
            ['Dhcp6', 'option-def'],
            {
                'name': 'vendor-210-option-201',
                'code': 201,
                'space': 'vendor-210',
                'type': 'binary',
            },
        )
        self.verify_config_object(
            obj,
            ['Dhcp6', 'option-def'],
            {
                'name': 'vendor-210-option-204',
                'code': 204,
                'space': 'vendor-210',
                'type': 'fqdn',
            },
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'tftp-servers', 'code': 2, 'space': 'cisco', 'data': [dns_1]},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {'name': 'vendor-opts', 'data': '210', 'always-send': True},
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {
                'name': 'vendor-210-option-201',
                'space': 'vendor-210',
                'code': 201,
                'data': '01020304',
                'csv-format': False,
                'always-send': True,
            },
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {
                'name': 'vendor-210-option-204',
                'space': 'vendor-210',
                'code': 204,
                'data': 'vendor.example',
                'always-send': True,
            },
        )
        self.verify_config_object(
            obj,
            conf_path + [0, 'subnet6', 0, 'option-data'],
            {
                'name': 'vendor-210-option-210',
                'space': 'vendor-210',
                'code': 210,
                'data': 'service.vendor.example',
                'always-send': True,
            },
        )

        self.assertTrue(process_named_running(PROCESS_NAME))

    def test_custom_vendor_option_validation(self):
        shared_net_name = 'SMOKE-5'
        pool = base_path + ['shared-network-name', shared_net_name, 'subnet', subnet]
        custom = pool + ['option', 'vendor-option', 'custom', '210', 'sub-option']

        def expect_failure(code, option_type, value):
            path = custom + [code]
            self.cli_set(path + ['type', option_type])
            self.cli_set(path + ['value', value])

            with self.assertRaises(ConfigSessionError):
                self.cli_commit()

            self.cli_delete(path)

        self.cli_set(pool + ['subnet-id', '1'])

        expect_failure('201', 'binary', '123')
        expect_failure('202', 'uint8', '256')
        expect_failure('203', 'int8', '128')
        expect_failure('204', 'boolean', 'yes')
        expect_failure('205', 'empty', 'unexpected')
        expect_failure('206', 'ipv6-prefix', '2001:db8::1/64')

        self.cli_set(custom + ['201', 'type', 'binary'])
        self.cli_set(custom + ['201', 'value', '1234'])
        self.cli_commit()

        self.assertTrue(process_named_running(PROCESS_NAME))

    def test_custom_vendor_option_cross_network_type_conflict(self):
        net_1 = 'SMOKE-6'
        net_2 = 'SMOKE-7'
        subnet_2 = '2001:db8:f00:1::/64'
        pool_1 = base_path + ['shared-network-name', net_1, 'subnet', subnet]
        pool_2 = base_path + ['shared-network-name', net_2, 'subnet', subnet_2]
        custom_1 = pool_1 + [
            'option',
            'vendor-option',
            'custom',
            '210',
            'sub-option',
            '201',
        ]
        custom_2 = pool_2 + [
            'option',
            'vendor-option',
            'custom',
            '210',
            'sub-option',
            '201',
        ]

        self.cli_set(pool_1 + ['subnet-id', '1'])
        self.cli_set(custom_1 + ['type', 'binary'])
        self.cli_set(custom_1 + ['value', '1234'])
        self.cli_set(pool_2 + ['subnet-id', '2'])
        self.cli_set(custom_2 + ['type', 'string'])
        self.cli_set(custom_2 + ['value', 'example-string'])

        with self.assertRaises(ConfigSessionError):
            self.cli_commit()


if __name__ == '__main__':
    unittest.main(verbosity=2, failfast=VyOSUnitTestSHIM.TestCase.debug_on())
