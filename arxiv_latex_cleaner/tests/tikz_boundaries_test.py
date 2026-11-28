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
"""Regression tests for externalized TikZ replacement boundaries."""

import unittest

from arxiv_latex_cleaner import tex_cleaning


class TikzBoundariesTest(unittest.TestCase):

  def test_input_inside_picture_does_not_end_replacement_early(self):
    source = (
        '\\tikzsetnextfilename{diagram}\n'
        '\\begin{tikzpicture}\n'
        '\\input{coordinates.tex}\n'
        '\\node{Diagram};\n'
        '\\end{tikzpicture}\n'
        'Following text.\n'
    )
    self.assertEqual(
        tex_cleaning._replace_tikzpictures(source, ['external/diagram.pdf']),
        '\\includegraphics{external/diagram.pdf}\nFollowing text.\n',
    )

  def test_intervening_text_is_not_removed(self):
    source = (
        '\\tikzsetnextfilename{diagram}\n'
        'Important explanatory text.\n'
        '\\begin{tikzpicture}\n'
        '\\node{Diagram};\n'
        '\\end{tikzpicture}\n'
    )
    self.assertEqual(
        tex_cleaning._replace_tikzpictures(source, ['external/diagram.pdf']),
        source,
    )

  def test_external_input_is_still_replaced(self):
    source = (
        '\\tikzsetnextfilename{diagram}%\n'
        '\\input{diagram.tikz}\n'
        'Following text.\n'
    )
    self.assertEqual(
        tex_cleaning._replace_tikzpictures(source, ['external/diagram.pdf']),
        '\\includegraphics{external/diagram.pdf}\nFollowing text.\n',
    )

  def test_missing_picture_does_not_consume_following_named_picture(self):
    source = (
        '\\tikzsetnextfilename{missing}\n'
        '\\tikzsetnextfilename{diagram}\n'
        '\\begin{tikzpicture}\n'
        '\\node{Diagram};\n'
        '\\end{tikzpicture}\n'
    )
    self.assertEqual(
        tex_cleaning._replace_tikzpictures(source, ['external/diagram.pdf']),
        '\\tikzsetnextfilename{missing}\n'
        '\\includegraphics{external/diagram.pdf}\n',
    )


if __name__ == '__main__':
  unittest.main()
