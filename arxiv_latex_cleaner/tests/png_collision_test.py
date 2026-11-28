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
"""Regression tests for colliding PNG-to-JPEG output names."""

import pathlib
import tempfile
import unittest

from PIL import Image
from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner


class PngCollisionTest(unittest.TestCase):

  def setUp(self):
    super().setUp()
    temp = tempfile.TemporaryDirectory()
    self.addCleanup(temp.cleanup)
    self.root = pathlib.Path(temp.name) / 'paper'
    self.root.mkdir()
    self.output = pathlib.Path(str(self.root) + '_arXiv')

  def _figure(self, name, color):
    path = self.root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new('RGB', (16, 16), color).save(path)

  def _run(self, source):
    (self.root / 'main.tex').write_text(source, encoding='utf-8')
    arxiv_latex_cleaner.run_arxiv_cleaner(
        cleaner_main.parse_arguments(
            [str(self.root), '--convert_png_to_jpg']
        )
    )
    return (self.output / 'main.tex').read_text()

  def test_same_basename_png_and_jpeg_both_preserved(self):
    self._figure('figures/plot.png', 'red')
    self._figure('figures/plot.jpg', 'blue')
    source = (
        '\\includegraphics{figures/plot.png}\n'
        '\\includegraphics{figures/plot.jpg}\n'
    )
    output = self._run(source)
    self.assertEqual(output.strip(), source.strip())
    for name in ('figures/plot.png', 'figures/plot.jpg'):
      self.assertEqual(
          (self.output / name).read_bytes(),
          (self.root / name).read_bytes(),
      )

  def test_case_insensitive_destination_collision(self):
    self._figure('plot.png', 'red')
    self._figure('plot.JPG', 'blue')
    output = self._run(
        '\\includegraphics{plot.png}\n\\includegraphics{plot.JPG}\n'
    )
    self.assertIn(r'\includegraphics{plot.png}', output)
    self.assertEqual(
        (self.output / 'plot.JPG').read_bytes(),
        (self.root / 'plot.JPG').read_bytes(),
    )
    self.assertTrue((self.output / 'plot.png').is_file())

  def test_different_directories_do_not_collide(self):
    self._figure('a/plot.png', 'red')
    self._figure('b/plot.jpg', 'blue')
    output = self._run(
        '\\includegraphics{a/plot.png}\n\\includegraphics{b/plot.jpg}\n'
    )
    self.assertIn(r'\includegraphics{a/plot.jpg}', output)
    self.assertTrue((self.output / 'a/plot.jpg').is_file())
    self.assertFalse((self.output / 'a/plot.png').exists())
    self.assertTrue((self.output / 'b/plot.jpg').is_file())


if __name__ == '__main__':
  unittest.main()
