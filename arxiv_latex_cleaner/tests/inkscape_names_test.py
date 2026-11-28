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
"""Regression tests for literal Inkscape overlay filename matching."""

import pathlib
import shutil
import tempfile
import unittest

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner
from arxiv_latex_cleaner import tex_cleaning


class InkscapeNamesTest(unittest.TestCase):

  def test_literal_plus_sign_matches_only_the_intended_overlay(self):
    self.assertEqual(
        tex_cleaning._replace_includesvg(
            r'\includesvg[width=2cm]{figures/plot+v1.svg}',
            [
                'svg-inkscape/plotv1_svg-tex.pdf_tex',
                'svg-inkscape/plot+v1_svg-tex.pdf_tex',
            ],
        ),
        r'\includeinkscape[width=2cm]{svg-inkscape/plot+v1_svg-tex.pdf_tex}',
    )

  def test_brackets_and_parentheses_are_literal(self):
    self.assertEqual(
        tex_cleaning._replace_includesvg(
            r'\includesvg{plot[1](a)}',
            ['svg-inkscape/plot[1](a)-tex.pdf_tex'],
        ),
        r'\includeinkscape{svg-inkscape/plot[1](a)-tex.pdf_tex}',
    )

  def test_suffix_lookalike_is_not_an_overlay(self):
    source = r'\includesvg{plot}'
    self.assertEqual(
        tex_cleaning._replace_includesvg(
            source, ['svg-inkscape/plot-tex.pdf_tex.old']
        ),
        source,
    )

  def test_ambiguous_overlay_names_are_not_guessed(self):
    source = r'\includesvg{plot}'
    self.assertEqual(
        tex_cleaning._replace_includesvg(
            source,
            ['a/plot-tex.pdf_tex', 'b/plot-tex.pdf_tex'],
        ),
        source,
    )

  def test_overlay_in_project_root_is_supported(self):
    self.assertEqual(
        tex_cleaning._replace_includesvg(
            r'\includesvg{plot}', ['plot-tex.pdf_tex']
        ),
        r'\includeinkscape{plot-tex.pdf_tex}',
    )

  def test_cleaner_preserves_the_selected_overlay_and_its_pdf(self):
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory) / 'paper'
      cache = root / 'svg-inkscape'
      cache.mkdir(parents=True)
      (root / 'main.tex').write_text(
          '\\includesvg{plot.v1.svg}\n', encoding='utf-8'
      )
      for name in ('plot.v1_svg-tex', 'plotXv1_svg-tex'):
        (cache / (name + '.pdf_tex')).write_text(
            '\\includegraphics{' + name + '.pdf}\n', encoding='utf-8'
        )
        shutil.copyfile(
            'test_data/tex/ext_tikz/test1.pdf', cache / (name + '.pdf')
        )
      arxiv_latex_cleaner.run_arxiv_cleaner(
          cleaner_main.parse_arguments(
              [str(root), '--svg_inkscape', 'svg-inkscape']
          )
      )
      output = pathlib.Path(str(root) + '_arXiv')
      self.assertIn(
          r'\includeinkscape{svg-inkscape/plot.v1_svg-tex.pdf_tex}',
          (output / 'main.tex').read_text(),
      )
      self.assertTrue((output / 'svg-inkscape/plot.v1_svg-tex.pdf_tex').is_file())
      self.assertTrue((output / 'svg-inkscape/plot.v1_svg-tex.pdf').is_file())
      self.assertFalse((output / 'svg-inkscape/plotXv1_svg-tex.pdf_tex').exists())
      self.assertFalse((output / 'svg-inkscape/plotXv1_svg-tex.pdf').exists())


if __name__ == '__main__':
  unittest.main()
