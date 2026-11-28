# Copyright 2026 Google LLC.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Regression tests for failed PDF compression."""

import os
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from arxiv_latex_cleaner import image_processing


@unittest.skipIf(os.name == 'nt', 'Fake Ghostscript uses a POSIX executable.')
class PdfCompressionFallbackTest(unittest.TestCase):

  def setUp(self):
    super().setUp()
    temp = tempfile.TemporaryDirectory()
    self.addCleanup(temp.cleanup)
    root = pathlib.Path(temp.name)
    self.src = root / 'src'
    self.dst = root / 'dst'
    self.bin = root / 'bin'
    for directory in (self.src, self.dst, self.bin):
      directory.mkdir()
    self.original = self.src / 'figure.pdf'
    shutil.copyfile('test_data/tex/ext_tikz/test1.pdf', self.original)

  def _install_fake_gs(self, body):
    executable = self.bin / 'gs'
    executable.write_text(
        '#!' + sys.executable + '\n'
        'import pathlib, sys, time\n'
        'output = pathlib.Path(next(arg.split("=", 1)[1] for arg in '
        'sys.argv[1:] if arg.startswith("-sOutputFile=")).replace("%%", "%"))\n'
        + body,
        encoding='utf-8',
    )
    executable.chmod(0o755)

  def _compress(self, timeout=5):
    with mock.patch.dict(os.environ, {'PATH': str(self.bin)}):
      image_processing._resize_pdf_figure(
          'figure.pdf', str(self.src), str(self.dst), 150, timeout=timeout
      )
    return (self.dst / 'figure.pdf').read_bytes()

  def test_nonzero_exit_discards_partial_output(self):
    self._install_fake_gs('output.write_bytes(b"%PDF-1.4\\npartial")\nsys.exit(7)\n')
    self.assertEqual(self._compress(), self.original.read_bytes())
    self.assertEqual(list(self.dst.iterdir()), [self.dst / 'figure.pdf'])

  def test_timeout_discards_partial_output(self):
    self._install_fake_gs('output.write_bytes(b"%PDF-1.4\\npartial")\ntime.sleep(10)\n')
    self.assertEqual(self._compress(timeout=0.2), self.original.read_bytes())
    self.assertEqual(list(self.dst.iterdir()), [self.dst / 'figure.pdf'])

  def test_missing_ghostscript_keeps_original(self):
    self.assertEqual(self._compress(), self.original.read_bytes())

  def test_success_without_output_keeps_original(self):
    self._install_fake_gs('sys.exit(0)\n')
    self.assertEqual(self._compress(), self.original.read_bytes())

  def test_success_with_empty_output_keeps_original(self):
    self._install_fake_gs('output.write_bytes(b"")\n')
    self.assertEqual(self._compress(), self.original.read_bytes())

  def test_success_publishes_compressed_output(self):
    compressed = b'%PDF-1.4\ncompressed fixture\n%%EOF\n'
    self._install_fake_gs(f'output.write_bytes({compressed!r})\n')
    self.assertEqual(self._compress(), compressed)
    self.assertEqual(list(self.dst.iterdir()), [self.dst / 'figure.pdf'])


if __name__ == '__main__':
  unittest.main()
