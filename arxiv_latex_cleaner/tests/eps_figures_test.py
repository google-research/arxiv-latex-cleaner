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
"""Tests for retaining referenced EPS figures and pre-converted PDF files."""

import pathlib
import tempfile
import unittest

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner


class EpsFiguresTest(unittest.TestCase):

  def setUp(self):
    super().setUp()
    temp = tempfile.TemporaryDirectory()
    self.addCleanup(temp.cleanup)
    self.root = pathlib.Path(temp.name) / 'paper'
    self.root.mkdir()
    self.output = pathlib.Path(str(self.root) + '_arXiv')

  def _write(self, name, data):
    path = self.root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

  def _run(self, reference):
    self._write('main.tex', (r'\includegraphics{' + reference + '}').encode())
    arxiv_latex_cleaner.run_arxiv_cleaner(
        cleaner_main.parse_arguments([str(self.root)])
    )

  def test_keep_explicit_eps_and_existing_converted_pdf(self):
    self._write('figures/plot.eps', b'%!PS-Adobe-3.0 EPSF-3.0')
    self._write('figures/plot-eps-converted-to.pdf', b'%PDF-1.4')
    self._write('figures/unused.eps', b'unused')
    self._write('figures/unused-eps-converted-to.pdf', b'unused')
    self._run('figures/plot.eps')
    for name, expected in (
        ('figures/plot.eps', b'%!PS-Adobe-3.0 EPSF-3.0'),
        ('figures/plot-eps-converted-to.pdf', b'%PDF-1.4'),
    ):
      self.assertEqual((self.output / name).read_bytes(), expected)
    self.assertFalse((self.output / 'figures/unused.eps').exists())
    self.assertFalse(
        (self.output / 'figures/unused-eps-converted-to.pdf').exists()
    )
    self.assertIn(
        r'\includegraphics{figures/plot.eps}',
        (self.output / 'main.tex').read_text(),
    )

  def test_omitted_extension_keeps_eps_and_converted_pdf(self):
    self._write('figures/plot.eps', b'EPS')
    self._write('figures/plot-eps-converted-to.pdf', b'PDF')
    self._run('figures/plot')
    self.assertTrue((self.output / 'figures/plot.eps').is_file())
    self.assertTrue(
        (self.output / 'figures/plot-eps-converted-to.pdf').is_file()
    )

  def test_no_converted_file_needed_for_eps_native_workflow(self):
    self._write('figures/plot.eps', b'EPS')
    self._run('figures/plot.eps')
    self.assertEqual((self.output / 'figures/plot.eps').read_bytes(), b'EPS')
    self.assertFalse(
        (self.output / 'figures/plot-eps-converted-to.pdf').exists()
    )

  def test_conversion_is_matched_by_full_path(self):
    self._write('figures/plot.eps', b'EPS')
    self._write('figures/plot-eps-converted-to.pdf', b'PDF')
    self._write('other/plot-eps-converted-to.pdf', b'Other PDF')
    self._run('figures/plot')
    self.assertTrue(
        (self.output / 'figures/plot-eps-converted-to.pdf').is_file()
    )
    self.assertFalse(
        (self.output / 'other/plot-eps-converted-to.pdf').exists()
    )

  def test_unused_root_eps_is_not_copied_as_support_file(self):
    self._write('unused.eps', b'Unused')
    self._write('plot.eps', b'EPS')
    self._run('plot')
    self.assertTrue((self.output / 'plot.eps').is_file())
    self.assertFalse((self.output / 'unused.eps').exists())


if __name__ == '__main__':
  unittest.main()
