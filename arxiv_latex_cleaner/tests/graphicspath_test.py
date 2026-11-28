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
"""Tests for literal graphics search paths in kept LaTeX sources."""

import pathlib
import tempfile
import unittest

from PIL import Image
from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner
from arxiv_latex_cleaner import image_processing


class GraphicsPathTest(unittest.TestCase):

  def setUp(self):
    super().setUp()
    temp = tempfile.TemporaryDirectory()
    self.addCleanup(temp.cleanup)
    self.root = pathlib.Path(temp.name) / 'paper'
    self.root.mkdir()
    self.output = pathlib.Path(str(self.root) + '_arXiv')

  def _figure(self, name):
    path = self.root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new('RGB', (4, 3), (50, 100, 200)).save(path)

  def _run(self, source, *options):
    (self.root / 'main.tex').write_text(source, encoding='utf-8')
    arxiv_latex_cleaner.run_arxiv_cleaner(
        cleaner_main.parse_arguments([str(self.root), *options])
    )

  def test_quoted_filename_in_search_path_is_retained(self):
    self._figure('assets/plot name.png')
    self._figure('assets/unused.png')
    self._run(
        '\\graphicspath{{./assets/}}\n'
        '\\includegraphics{"plot name.png"}\n'
    )
    self.assertTrue((self.output / 'assets/plot name.png').is_file())
    self.assertFalse((self.output / 'assets/unused.png').exists())

  def test_graphicspath_in_preamble_applies_to_nested_tex(self):
    self._figure('first/one.png')
    self._figure('second/sub/two.png')
    (self.root / 'sections').mkdir()
    (self.root / 'sections/part.tex').write_text(
        '\\includegraphics{"one.png"}\n'
        '\\includegraphics{"sub/two"}\n',
        encoding='utf-8',
    )
    self._run(
        '\\graphicspath{{first/}{second/}}\n\\input{sections/part}\n'
    )
    self.assertTrue((self.output / 'first/one.png').is_file())
    self.assertTrue((self.output / 'second/sub/two.png').is_file())

  def test_png_conversion_preserves_indirect_reference(self):
    self._figure('assets/plot.png')
    self._figure('direct.png')
    self._run(
        '\\graphicspath{{assets/}}\n'
        '\\includegraphics{plot.png}\n'
        '\\includegraphics{direct.png}\n',
        '--convert_png_to_jpg',
    )
    self.assertTrue((self.output / 'assets/plot.png').is_file())
    self.assertFalse((self.output / 'assets/plot.jpg').exists())
    self.assertTrue((self.output / 'direct.jpg').is_file())
    source = (self.output / 'main.tex').read_text()
    self.assertIn(r'\includegraphics{plot.png}', source)
    self.assertIn(r'\includegraphics{direct.jpg}', source)

  def test_ambiguous_search_paths_keep_all_possible_originals(self):
    for path in ('plot.png', 'first/plot.png', 'second/plot.png'):
      self._figure(path)
    self._run(
        '\\graphicspath{{first/}{second/}}\n'
        '\\includegraphics{plot.png}\n',
        '--convert_png_to_jpg',
    )
    for path in ('plot.png', 'first/plot.png', 'second/plot.png'):
      self.assertTrue((self.output / path).is_file(), path)

  def test_reject_dynamic_or_external_paths_and_literal_examples(self):
    content = (
        '% \\graphicspath{{comment/}}\n'
        '\\begin{verbatim}\n\\graphicspath{{example/}}\n\\end{verbatim}\n'
        '\\verb|\\graphicspath{{inline/}}|\n'
        '\\graphicspath{{../outside/}{\\custom/}{assets/}}\n'
        '\\includegraphics{"plot.png"}\n'
    )
    actual = image_processing._find_graphicspath_figures(
        [
            'comment/plot.png', 'example/plot.png', 'inline/plot.png',
            'outside/plot.png', 'assets/plot.png',
        ],
        {'main.tex': content},
        ['main.tex'],
    )
    self.assertEqual(actual, {'assets/plot.png'})


if __name__ == '__main__':
  unittest.main()
