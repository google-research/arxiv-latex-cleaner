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
"""Regression tests for opt-in frozen minted caches."""

import pathlib
import tempfile
import unittest

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner
from arxiv_latex_cleaner import file_ops
from arxiv_latex_cleaner import tex_cleaning


class MintedCacheTest(unittest.TestCase):

  def setUp(self):
    super().setUp()
    temp = tempfile.TemporaryDirectory()
    self.addCleanup(temp.cleanup)
    self.root = pathlib.Path(temp.name) / 'paper'
    self.root.mkdir()
    self.output = pathlib.Path(str(self.root) + '_arXiv')

  def _write(self, name, text):
    path = self.root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')

  def _run(self, *args):
    arxiv_latex_cleaner.run_arxiv_cleaner(
        cleaner_main.parse_arguments([str(self.root), *args])
    )

  def test_preserve_v2_cache_and_replace_finalize_option(self):
    self._write('main.tex', r'\usepackage[finalizecache,linenos]{minted}')
    self._write('_minted-main/listing1.pygtex', 'highlighted code')
    self._write('_minted-main/default.pygstyle', 'style')
    self._write('_minted-main/private.txt', 'unrelated')
    self._run('--freeze_minted_cache', '_minted-main')
    output = (self.output / 'main.tex').read_text()
    self.assertIn(
        r'\usepackage[linenos,frozencache,cachedir=_minted-main]{minted}',
        output,
    )
    self.assertEqual(
        (self.output / '_minted-main/listing1.pygtex').read_text(),
        'highlighted code',
    )
    self.assertTrue((self.output / '_minted-main/default.pygstyle').is_file())
    self.assertFalse((self.output / '_minted-main/private.txt').exists())

  def test_preserve_v3_cache_in_custom_directory(self):
    self._write('main.tex', r'\usepackage[cachedir=old]{minted}')
    self._write('build/cache/example.highlight.minted', 'highlight')
    self._write('build/cache/example.index.minted', 'index')
    self._run('--freeze_minted_cache', 'build/cache')
    self.assertIn(
        r'\usepackage[frozencache,cachedir=build/cache]{minted}',
        (self.output / 'main.tex').read_text(),
    )
    self.assertTrue((self.output / 'build/cache/example.highlight.minted').is_file())
    self.assertTrue((self.output / 'build/cache/example.index.minted').is_file())

  def test_default_does_not_copy_cache(self):
    self._write('main.tex', r'\usepackage{minted}')
    self._write('_minted/example.highlight.minted', 'highlight')
    self._run()
    self.assertIn(r'\usepackage{minted}', (self.output / 'main.tex').read_text())
    self.assertFalse((self.output / '_minted').exists())

  def test_missing_cache_and_outside_project_rejected(self):
    for cache in ('_minted', '../other', '/tmp/cache', '.'):
      with self.subTest(cache=cache):
        with self.assertRaises(ValueError):
          file_ops._find_minted_cache_files(str(self.root), cache)

  def test_cache_symlink_cannot_copy_outside_project(self):
    self._write('_minted/default.pygstyle', 'style')
    outside = self.root.parent / 'outside.pygtex'
    outside.write_text('outside', encoding='utf-8')
    link = self.root / '_minted/outside.pygtex'
    try:
      link.symlink_to(outside)
    except (OSError, NotImplementedError):
      self.skipTest('Symlinks unavailable')
    _, files = file_ops._find_minted_cache_files(str(self.root), '_minted')
    self.assertEqual(files, ['_minted/default.pygstyle'])

  def test_rewrite_keeps_braced_options_and_skips_examples(self):
    prefix = (
        '% \\usepackage{minted}\n'
        '\\begin{verbatim}\n\\usepackage{minted}\n\\end{verbatim}\n'
        '\\verb|\\usepackage{minted}|\n'
    )
    source = prefix + r'\usepackage[foo={x,y},frozencache=false]{minted}'
    result, count = tex_cleaning._freeze_minted_cache(source, '_minted')
    self.assertEqual(count, 1)
    self.assertEqual(
        result,
        prefix + r'\usepackage[foo={x,y},frozencache,cachedir=_minted]{minted}',
    )

  def test_missing_package_declaration_fails(self):
    self._write('main.tex', r'\documentclass{article}')
    self._write('_minted/example.highlight.minted', 'highlight')
    with self.assertRaisesRegex(ValueError, 'No standalone minted'):
      self._run('--freeze_minted_cache', '_minted')


if __name__ == '__main__':
  unittest.main()
