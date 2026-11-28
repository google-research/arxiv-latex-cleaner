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
"""Regression tests for finite, ordered custom pattern replacements."""

import subprocess
import sys
import unittest

from arxiv_latex_cleaner import tex_cleaning


class PatternReplacementTest(unittest.TestCase):

  def _replace(self, source, rules):
    # Use a subprocess timeout so a regression cannot hang the test suite.
    program = (
        'from arxiv_latex_cleaner.tex_cleaning import _find_and_replace_patterns\n'
        'import sys\n'
        f'sys.stdout.write(_find_and_replace_patterns({source!r}, {rules!r}))\n'
    )
    completed = subprocess.run(
        [sys.executable, '-c', program],
        capture_output=True, text=True, check=True, timeout=2,
    )
    return completed.stdout

  def test_identity_replacement_terminates(self):
    self.assertEqual(
        self._replace('abc abc', [{
            'pattern': '(?P<word>abc)',
            'insertion': '{word}',
            'description': 'identity',
        }]),
        'abc abc',
    )

  def test_replacement_matching_its_own_pattern_is_not_reprocessed(self):
    self.assertEqual(
        self._replace('a a', [{
            'pattern': 'a', 'insertion': 'aa', 'description': 'expand',
        }]),
        'aa aa',
    )

  def test_zero_width_pattern_terminates(self):
    self.assertEqual(
        self._replace('ab', [{
            'pattern': '(?=b)', 'insertion': 'X', 'description': 'insert',
        }]),
        'aXb',
    )

  def test_rules_are_applied_in_order(self):
    self.assertEqual(
        tex_cleaning._find_and_replace_patterns('a a', [
            {'pattern': 'a', 'insertion': 'b', 'description': 'first'},
            {'pattern': 'b', 'insertion': 'c', 'description': 'second'},
        ]),
        'c c',
    )

  def test_whitespace_and_named_capture_groups(self):
    self.assertEqual(
        self._replace('x x', [{
            'pattern': '(?P<letter>x)',
            'insertion': ' y {letter} ',
            'description': 'spacing',
            'strip_whitespace': False,
        }]),
        ' y x   y x ',
    )


if __name__ == '__main__':
  unittest.main()
