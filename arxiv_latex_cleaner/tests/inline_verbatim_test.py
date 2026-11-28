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
"""Regression tests for comments near inline verbatim commands."""

import unittest

from arxiv_latex_cleaner import tex_cleaning


class InlineVerbatimTest(unittest.TestCase):

  def test_percent_inside_inline_verbatim_is_literal(self):
    text = r'Use \verb|a%b| here.' + '\n'
    self.assertEqual(tex_cleaning._remove_comments_inline(text), text)

  def test_starred_verb_with_percent_delimiter_and_real_comment(self):
    text = r'\verb*%a b% % private note' + '\n'
    self.assertEqual(
        tex_cleaning._remove_comments_inline(text),
        r'\verb*%a b% %' + '\n',
    )

  def test_auto_ignore_inside_inline_verbatim_is_not_a_directive(self):
    text = r'\verb|%auto-ignore example| text' + '\n'
    self.assertEqual(tex_cleaning._remove_comments_inline(text), text)

  def test_percent_in_verb_does_not_hide_following_environment(self):
    text = (
        '\\verb|a%b| \\begin{verbatim}\n'
        'x % y\n'
        '\\end{verbatim}\n'
        'Text % private note\n'
    )
    self.assertEqual(
        tex_cleaning._remove_comments(text),
        text.replace('Text % private note', 'Text %'),
    )

  def test_inline_example_of_begin_verbatim_is_not_an_environment(self):
    text = (
        '\\verb|\\begin{verbatim}|\n'
        'Text % private note\n'
        '\\verb|\\end{verbatim}|\n'
    )
    self.assertEqual(
        tex_cleaning._remove_comments(text),
        text.replace('Text % private note', 'Text %'),
    )

  def test_escaped_backslash_does_not_start_inline_verbatim(self):
    text = r'\\verb|a%b| text' + '\n'
    self.assertEqual(
        tex_cleaning._remove_comments_inline(text), r'\\verb|a%' + '\n'
    )

  def test_real_comment_before_inline_verbatim_is_removed(self):
    text = r'Text % \verb|a%b|' + '\n'
    self.assertEqual(tex_cleaning._remove_comments_inline(text), 'Text %\n')


if __name__ == '__main__':
  unittest.main()
