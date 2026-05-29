import importlib.util
import json
import os
from unittest import TestCase
from unittest.mock import patch

from vyos import ConfigError
from vyos.kea import kea6_parse_option_defs
from vyos.kea import kea6_parse_options
from vyos.template import render_to_string


def _option(option_type, value=None, always_send=True):
    option = {'type': option_type}

    if value is not None:
        option['value'] = value

    if always_send:
        option['always_send'] = {}

    return option


def _load_dhcpv6_module():
    module_path = os.path.join(
        os.getcwd(), 'src', 'conf_mode', 'service_dhcpv6-server.py'
    )
    spec = importlib.util.spec_from_file_location('service_dhcpv6_server', module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestKeaDhcpv6CustomVendorOptions(TestCase):
    def test_enterprise_210_option_defs_and_data(self):
        option_config = {
            'vendor_option': {
                'custom': {
                    '210': {
                        'sub_option': {
                            '201': _option('binary', '01020304'),
                            '202': _option('string', 'example-string'),
                            '204': _option('fqdn', 'vendor.example'),
                        }
                    }
                }
            }
        }
        shared_networks = {
            'HGW-PD': {
                'subnet': {
                    'fd00:0:0:3::/64': {
                        'subnet_id': '1',
                        'option': option_config,
                    }
                }
            }
        }

        self.assertEqual(
            kea6_parse_option_defs(shared_networks),
            [
                {
                    'name': 'vendor-210-option-201',
                    'code': 201,
                    'space': 'vendor-210',
                    'type': 'binary',
                },
                {
                    'name': 'vendor-210-option-202',
                    'code': 202,
                    'space': 'vendor-210',
                    'type': 'string',
                },
                {
                    'name': 'vendor-210-option-204',
                    'code': 204,
                    'space': 'vendor-210',
                    'type': 'fqdn',
                },
            ],
        )
        self.assertEqual(
            kea6_parse_options(option_config),
            [
                {'name': 'vendor-opts', 'data': '210', 'always-send': True},
                {
                    'name': 'vendor-210-option-201',
                    'space': 'vendor-210',
                    'code': 201,
                    'data': '01020304',
                    'csv-format': False,
                    'always-send': True,
                },
                {
                    'name': 'vendor-210-option-202',
                    'space': 'vendor-210',
                    'code': 202,
                    'data': 'example-string',
                    'always-send': True,
                },
                {
                    'name': 'vendor-210-option-204',
                    'space': 'vendor-210',
                    'code': 204,
                    'data': 'vendor.example',
                    'always-send': True,
                },
            ],
        )

    def test_multiple_enterprises(self):
        shared_networks = {
            'NET1': {
                'subnet': {
                    '2001:db8:1::/64': {
                        'subnet_id': '1',
                        'option': {
                            'vendor_option': {
                                'custom': {
                                    '210': {
                                        'sub_option': {
                                            '201': _option('binary', '0011')
                                        }
                                    },
                                    '9999': {
                                        'sub_option': {
                                            '1': _option('string', 'example')
                                        }
                                    },
                                }
                            }
                        },
                    }
                }
            }
        }

        self.assertEqual(
            kea6_parse_option_defs(shared_networks),
            [
                {
                    'name': 'vendor-210-option-201',
                    'code': 201,
                    'space': 'vendor-210',
                    'type': 'binary',
                },
                {
                    'name': 'vendor-9999-option-1',
                    'code': 1,
                    'space': 'vendor-9999',
                    'type': 'string',
                },
            ],
        )

    def test_duplicate_same_enterprise_code_type_is_deduplicated(self):
        shared_networks = {
            'NET1': {
                'subnet': {
                    '2001:db8:1::/64': {
                        'subnet_id': '1',
                        'option': {
                            'vendor_option': {
                                'custom': {
                                    '210': {
                                        'sub_option': {
                                            '201': _option('binary', '0011')
                                        }
                                    }
                                }
                            }
                        },
                    }
                }
            },
            'NET2': {
                'subnet': {
                    '2001:db8:2::/64': {
                        'subnet_id': '2',
                        'option': {
                            'vendor_option': {
                                'custom': {
                                    '210': {
                                        'sub_option': {
                                            '201': _option('binary', '2233')
                                        }
                                    }
                                }
                            }
                        },
                    }
                }
            },
        }

        self.assertEqual(len(kea6_parse_option_defs(shared_networks)), 1)

    def test_cross_network_type_conflict_is_verify_error(self):
        service_dhcpv6 = _load_dhcpv6_module()
        config = {
            'shared_network_name': {
                'NET1': {
                    'subnet': {
                        '2001:db8:1::/64': {
                            'subnet_id': '1',
                            'option': {
                                'vendor_option': {
                                    'custom': {
                                        '210': {
                                            'sub_option': {
                                                '201': _option('binary', '0011')
                                            }
                                        }
                                    }
                                }
                            },
                        }
                    }
                },
                'NET2': {
                    'subnet': {
                        '2001:db8:2::/64': {
                            'subnet_id': '2',
                            'option': {
                                'vendor_option': {
                                    'custom': {
                                        '210': {
                                            'sub_option': {
                                                '201': _option('string', 'conflict')
                                            }
                                        }
                                    }
                                }
                            },
                        }
                    }
                },
            }
        }

        with patch.object(service_dhcpv6, 'is_subnet_connected', return_value=True):
            with self.assertRaises(ConfigError):
                service_dhcpv6.verify(config)

    def test_custom_vendor_value_validation(self):
        service_dhcpv6 = _load_dhcpv6_module()

        for option_type, value in (
            ('binary', '123'),
            ('boolean', 'yes'),
            ('int8', '128'),
            ('uint16', '65536'),
            ('ipv4-address', '2001:db8::1'),
            ('ipv6-address', '192.0.2.1'),
            ('ipv6-prefix', '192.0.2.0/24'),
        ):
            config = {
                'shared_network_name': {
                    'NET1': {
                        'subnet': {
                            '2001:db8:1::/64': {
                                'subnet_id': '1',
                                'option': {
                                    'vendor_option': {
                                        'custom': {
                                            '210': {
                                                'sub_option': {
                                                    '201': _option(
                                                        option_type, value
                                                    )
                                                }
                                            }
                                        }
                                    }
                                },
                            }
                        }
                    }
                }
            }

            with patch.object(service_dhcpv6, 'is_subnet_connected', return_value=True):
                with self.assertRaises(ConfigError, msg=f'{option_type} {value}'):
                    service_dhcpv6.verify(config)

    def test_missing_type_raises_config_error_in_option_def_parser(self):
        shared_networks = {
            'NET1': {
                'subnet': {
                    '2001:db8:1::/64': {
                        'subnet_id': '1',
                        'option': {
                            'vendor_option': {
                                'custom': {
                                    '210': {
                                        'sub_option': {
                                            '201': {'value': '0011'}
                                        }
                                    }
                                }
                            }
                        },
                    }
                }
            }
        }

        with self.assertRaises(ConfigError):
            kea6_parse_option_defs(shared_networks)

    def test_no_option_def_key_without_custom_vendor_options(self):
        rendered = render_to_string(
            'dhcp-server/kea-dhcp6.conf.j2',
            {
                'lease_file': '/tmp/dhcp6-leases.csv',
                'log_level': 'info',
                'machine': 'x86_64',
                'shared_network_name': {
                    'NET1': {
                        'subnet': {
                            '2001:db8:1::/64': {
                                'subnet_id': '1',
                                'option': {'name_server': ['2001:db8::1']},
                            }
                        }
                    }
                },
            },
            location='data/templates',
        )
        config = json.loads(rendered)

        self.assertNotIn('option-def', config['Dhcp6'])
