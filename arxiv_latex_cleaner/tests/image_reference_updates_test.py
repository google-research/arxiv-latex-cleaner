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
"""Regression tests for precise image filename updates."""

import pathlib
import tempfile
import unittest

from PIL import Image
from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner
from arxiv_latex_cleaner import image_processing


class ImageReferenceUpdatesTest(unittest.TestCase):

  def test_extensionless_and_explicit_references_updated_together(self):
    source = r'\includegraphics{fig.png} \includegraphics{fig}'
    contents = {'main.tex': source}
    image_processing._update_image_references(contents, 'fig.png', 'fig.jpg')
    self.assertEqual(
        contents['main.tex'],
        r'\includegraphics{fig.jpg} \includegraphics{fig.jpg}',
    )

  def test_other_extensions_and_longer_names_unchanged(self):
    source = (
        r'\includegraphics{fig} \includegraphics{fig.pdf} '
        r'\includegraphics{figure.png} \includegraphics{other/fig.png} '
        r'\includegraphics{prefixfig.png} \label{fig:result}'
    )
    contents = {'main.tex': source}
    image_processing._update_image_references(contents, 'fig.png', 'fig.jpg')
    self.assertEqual(
        contents['main.tex'],
        source.replace(r'\includegraphics{fig}', r'\includegraphics{fig.jpg}'),
    )

  def test_explicit_filename_does_not_match_longer_filename(self):
    source = r'\includegraphics{fig.png} \includegraphics{other/fig.png}'
    contents = {'main.tex': source}
    image_processing._update_image_references(contents, 'fig.png', 'fig.jpg')
    self.assertEqual(
        contents['main.tex'],
        r'\includegraphics{fig.jpg} \includegraphics{other/fig.png}',
    )

  def test_parent_relative_and_comment_split_extension(self):
    contents = {
        'sections/part.tex': (
            '\\includegraphics{../images/fig%\n.png}\n'
            '\\includegraphics{../images/fig}\n'
            '\\includegraphics{./images/fig.png}\n'
        ),
    }
    image_processing._update_image_references(
        contents, 'images/fig.png', 'images/fig.jpg'
    )
    self.assertEqual(
        contents['sections/part.tex'],
        '\\includegraphics{../images/fig%\n.jpg}\n'
        '\\includegraphics{../images/fig.jpg}\n'
        '\\includegraphics{./images/fig.jpg}\n',
    )

  def test_full_cleaner_preserves_distinct_figure(self):
    with tempfile.TemporaryDirectory() as tmp:
      root = pathlib.Path(tmp) / 'paper'
      root.mkdir()
      (root / 'other').mkdir()
      Image.new('RGB', (16, 16), 'red').save(root / 'fig.png')
      Image.new('RGB', (16, 16), 'blue').save(root / 'other/fig.png')
      (root / 'main.tex').write_text(
          '\\includegraphics{fig.png}\n'
          '\\includegraphics{other/fig.png}\n',
          encoding='utf-8',
      )
      arxiv_latex_cleaner.run_arxiv_cleaner(
          cleaner_main.parse_arguments([str(root), '--convert_png_to_jpg'])
      )
      output = pathlib.Path(str(root) + '_arXiv')
      self.assertEqual(
          (output / 'main.tex').read_text().strip(),
          '\\includegraphics{fig.jpg}\n\\includegraphics{other/fig.jpg}',
      )
      for filename in ('fig.jpg', 'other/fig.jpg'):
        self.assertTrue((output / filename).is_file())


if __name__ == '__main__':
  unittest.main()
