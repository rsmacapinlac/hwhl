"""Render the real nftables template against the host's approved account exception."""
from pathlib import Path
import unittest

import jinja2
import yaml

ROLE = Path(__file__).resolve().parents[1]


class AccountLanAllowTests(unittest.TestCase):
    def test_cheryl_bluebubbles_rule_survives_stale_assistant_inventory(self):
        context = yaml.safe_load((ROLE / 'defaults/main.yml').read_text())
        context.update({
            'inventory_hostname': 'assistants.int.macapinlac.network',
            # The synced account list is currently stale; never render it onto live state.
            'hermes_family_assistants': [
                {'name': 'ritchie', 'webapp': {'port': 9119}, 'lan_open': True,
                 'lan_allow': [{'addr': '10.1.0.231', 'port': 1234}]},
            ],
        })
        template = jinja2.Environment(undefined=jinja2.StrictUndefined).from_string(
            (ROLE / 'templates/nftables.conf.j2').read_text())
        rendered = template.render(**context)
        expected = 'meta skuid "cheryl" ip daddr 10.1.0.234 tcp dport 1234 accept'
        self.assertEqual(rendered.count(expected), 1)
        self.assertLess(rendered.index(expected), rendered.index('ip daddr @lan counter reject'))
        self.assertNotIn('meta skuid "cheryl" ip daddr @lan accept', rendered)
        actual = 'meta skuid "cheryl" ip daddr 10.1.0.42 tcp dport 443 accept'
        self.assertEqual(rendered.count(actual), 1)
        self.assertLess(rendered.index(actual), rendered.index('ip daddr @lan counter reject'))
        self.assertNotIn('ip daddr 10.1.0.42 tcp dport 443 accept\n',
                         rendered.replace(actual + '\n', ''))


if __name__ == '__main__':
    unittest.main()
