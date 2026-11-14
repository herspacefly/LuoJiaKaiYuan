"""Tool-byte preparation tests with synthetic archives; no external execution."""
import importlib.util
import io
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('prepare_tool',HERE/'prepare_tool.py')
prepare=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


def archive(entries):
    data=io.BytesIO()
    with tarfile.open(fileobj=data,mode='w:gz') as out:
        for name,kind in entries:
            item=tarfile.TarInfo(name)
            if kind=='file':
                item.size=4
                out.addfile(item,io.BytesIO(b'data'))
            else:
                item.type=tarfile.SYMTYPE
                item.linkname='../outside'
                out.addfile(item)
    return data.getvalue()


class PrepareTests(unittest.TestCase):
    def test_reads_only_named_binary_without_extracting_paths(self):
        self.assertEqual(prepare.unpack(archive([('../outside','file'),('gitleaks','file')])),b'data')

    def test_rejects_missing_duplicate_and_symlink_binary(self):
        for entries in [[],[('gitleaks','file')]*2,[('gitleaks','link')]]:
            with self.subTest(entries=entries):
                with self.assertRaises(ValueError):prepare.unpack(archive(entries))

    def test_existing_bad_artifact_is_not_overwritten_or_executed(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'tool';path.write_bytes(b'wrong')
            with patch.object(prepare,'TARGET',path):
                with self.assertRaisesRegex(ValueError,'LOCAL_INTEGRITY'):prepare.prepare()
            self.assertEqual(path.read_bytes(),b'wrong')

    def test_download_limits(self):
        class Response:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,n):return b'x'*9
        with patch.object(prepare,'LIMIT',8),patch('urllib.request.urlopen',return_value=Response()):
            with self.assertRaisesRegex(ValueError,'DOWNLOAD_LIMIT'):prepare.download('https://example.invalid')


if __name__=='__main__':unittest.main()
