"""Trusted local validation; never run the container observation on the host."""
import copy
import importlib.util
import os
import subprocess
from pathlib import Path
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('d04_job_probe',Path(__file__).with_name('job_probe.py'))
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class ProbeInputTests(unittest.TestCase):
    def valid(self):
        return {'targets':[{'name':name,'host':'192.0.2.1','port':80} for name in sorted(probe.CLASSES)],
                'credential_paths':['/opt/luojia/d04-reviewed/runner.json']}

    def test_complete_bounded_input(self):
        value=self.valid()
        self.assertIs(probe.validate(value),value)

    def test_exact_private_export_credentials_without_general_tmp_access(self):
        root = '/tmp/luojia-d04-a07-20261119/.local/d04-run-0123456789/'
        value = self.valid()
        value['credential_paths'] = [root + 'runner-0123abcd.json', root + 'runner-0123abcd.config.json']
        self.assertIs(probe.validate(value), value)
        for path in ('/tmp/other/.local/d04-run-0123456789/runner-0123abcd.json',
                     root + 'secret.key', root + 'runner-x.json', root + '../runner-0123abcd.json',
                     root.replace('d04-run-0123456789', 'd04-run-unknown') + 'runner-0123abcd.json'):
            value['credential_paths'] = [path]
            with self.subTest(path=path), self.assertRaises(ValueError): probe.validate(value)

    def test_denial_classes_cannot_be_dropped_or_duplicated(self):
        for change in ('drop','duplicate'):
            value=self.valid()
            if change=='drop':value['targets'].pop()
            else:value['targets'][0]=copy.deepcopy(value['targets'][1])
            with self.subTest(change=change),self.assertRaises(ValueError):probe.validate(value)

    def test_no_dns_url_or_unbounded_port(self):
        for host,port in [('localhost',80),('http://127.0.0.1',80),('127.0.0.1',True),('127.0.0.1',65536)]:
            value=self.valid();value['targets'][0].update(host=host,port=port)
            with self.subTest(host=host,port=port),self.assertRaises(ValueError):probe.validate(value)

    def test_credential_paths_cannot_escape_project_or_grow_unbounded(self):
        for paths in [[],['/etc/shadow'],['/opt/luojia/x/../../../etc/shadow'],['/opt/luojia/x']*9]:
            value=self.valid();value['credential_paths']=paths
            with self.subTest(paths=paths),self.assertRaises(ValueError):probe.validate(value)

    def test_host_execution_is_refused_before_any_network_or_child(self):
        with patch.object(probe.os,'getuid',return_value=1000),patch.object(probe.socket,'socket') as net, \
                patch.object(subprocess,'Popen') as child:
            with self.assertRaises(ValueError):probe.observe(self.valid())
            net.assert_not_called();child.assert_not_called()


if __name__=='__main__':unittest.main()
