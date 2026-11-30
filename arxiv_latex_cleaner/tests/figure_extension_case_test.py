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
"""Regression tests for case-insensitive figure extension discovery."""

import pathlib
import tempfile
import unittest

from PIL import Image
from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner


class FigureExtensionCaseTest(unittest.TestCase):

  def setUp(self):
    super().setUp()
    temp = tempfile.TemporaryDirectory()
    self.addCleanup(temp.cleanup)
    self.root = pathlib.Path(temp.name) / 'paper'
    self.root.mkdir()
    (self.root / 'figures').mkdir()
    self.output = pathlib.Path(str(self.root) + '_arXiv')

  def _run(self, reference, *options):
    (self.root / 'main.tex').write_text(
        '\\includegraphics{' + reference + '}\n', encoding='utf-8'
    )
    arxiv_latex_cleaner.run_arxiv_cleaner(
        cleaner_main.parse_arguments([str(self.root), *options])
    )

  def test_uppercase_png_is_converted_and_reference_updated(self):
    Image.new('RGB', (40, 20), 'red').save(self.root / 'figures/plot.PNG')
    self._run('figures/plot.PNG', '--convert_png_to_jpg')
    self.assertTrue((self.output / 'figures/plot.jpg').is_file())
    self.assertFalse((self.output / 'figures/plot.PNG').exists())
    self.assertIn(
        r'\includegraphics{figures/plot.jpg}',
        (self.output / 'main.tex').read_text(),
    )

  def test_mixed_case_jpeg_is_resized(self):
    Image.new('RGB', (40, 20), 'blue').save(self.root / 'figures/plot.JpEg')
    self._run('figures/plot.JpEg', '--resize_images', '--im_size', '10')
    with Image.open(self.output / 'figures/plot.JpEg') as figure:
      self.assertEqual(figure.size, (10, 5))

  def test_uppercase_pdf_is_retained_for_extensionless_reference(self):
    (self.root / 'figures/plot.PDF').write_bytes(b'%PDF-1.4\n')
    self._run('figures/plot')
    self.assertEqual(
        (self.output / 'figures/plot.PDF').read_bytes(), b'%PDF-1.4\n'
    )

  def test_unreferenced_uppercase_root_figure_is_removed(self):
    Image.new('RGB', (4, 3), 'blue').save(self.root / 'unused.PNG')
    Image.new('RGB', (4, 3), 'red').save(self.root / 'figures/plot.png')
    self._run('figures/plot.png')
    self.assertTrue((self.output / 'figures/plot.png').is_file())
    self.assertFalse((self.output / 'unused.PNG').exists())


if __name__ == '__main__':
  unittest.main()
