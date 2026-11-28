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
"""Regression tests for preserving images already within the resize limit."""

import pathlib
import tempfile
import unittest

from PIL import Image, PngImagePlugin
from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner


class UnresizedImagesTest(unittest.TestCase):

  def setUp(self):
    super().setUp()
    temp = tempfile.TemporaryDirectory()
    self.addCleanup(temp.cleanup)
    self.root = pathlib.Path(temp.name) / 'paper'
    self.root.mkdir()
    self.output = pathlib.Path(str(self.root) + '_arXiv')

  def _run(self, filename, *options):
    (self.root / 'main.tex').write_text(
        '\\includegraphics{' + filename + '}\n', encoding='utf-8'
    )
    arxiv_latex_cleaner.run_arxiv_cleaner(
        cleaner_main.parse_arguments([
            str(self.root), '--resize_images', '--im_size', '100', *options
        ])
    )
    return self.output / filename

  def test_small_jpeg_is_copied_without_reencoding(self):
    filename = 'small.jpg'
    exif = Image.Exif()
    exif[270] = 'Figure description'
    Image.new('RGB', (50, 25), 'red').save(
        self.root / filename, quality=35, exif=exif
    )
    result = self._run(filename)
    self.assertEqual(result.read_bytes(), (self.root / filename).read_bytes())

  def test_png_at_exact_limit_keeps_text_metadata(self):
    filename = 'exact.png'
    info = PngImagePlugin.PngInfo()
    info.add_text('Description', 'Original annotation')
    Image.new('RGBA', (100, 30), (0, 0, 255, 128)).save(
        self.root / filename, pnginfo=info
    )
    result = self._run(filename)
    self.assertEqual(result.read_bytes(), (self.root / filename).read_bytes())

  def test_per_file_allowlist_prevents_unnecessary_reencoding(self):
    filename = 'allowlisted.jpeg'
    Image.new('RGB', (150, 100), 'green').save(
        self.root / filename, quality=45
    )
    result = self._run(
        filename, '--images_allowlist', '{"allowlisted.jpeg": 200}'
    )
    self.assertEqual(result.read_bytes(), (self.root / filename).read_bytes())

  def test_oversized_jpeg_is_still_resized(self):
    filename = 'large.jpg'
    Image.new('RGB', (200, 100), 'blue').save(self.root / filename)
    result = self._run(filename)
    with Image.open(result) as figure:
      self.assertEqual(figure.size, (100, 50))

  def test_requested_png_conversion_still_occurs_for_small_image(self):
    filename = 'small.png'
    Image.new('RGB', (20, 10), 'red').save(self.root / filename)
    self._run(filename, '--convert_png_to_jpg')
    self.assertFalse((self.output / filename).exists())
    self.assertTrue((self.output / 'small.jpg').is_file())


if __name__ == '__main__':
  unittest.main()
