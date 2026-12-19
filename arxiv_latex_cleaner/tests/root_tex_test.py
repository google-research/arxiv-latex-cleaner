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
"""Tests for keeping only documents and referenced TeX files in the root."""

import pathlib
import tempfile
import unittest
from unittest import mock

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner
from arxiv_latex_cleaner import tex_cleaning

_MAIN = '\\documentclass{article}\n\\begin{document}\n%s\n\\end{document}\n'


class RootTexTest(unittest.TestCase):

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

  def _kept(self, name):
    return (self.output / name).is_file()

  def test_unreferenced_root_tex_without_documentclass_is_removed(self):
    self._write('main.tex', _MAIN % 'Hello')
    self._write('notes.tex', 'TODO: private notes for co-authors.')
    self._run()
    self.assertTrue(self._kept('main.tex'))
    self.assertFalse(self._kept('notes.tex'))

  def test_referenced_root_tex_is_kept(self):
    self._write('main.tex', _MAIN % '\\input{intro}\\include{appendix}')
    self._write('intro.tex', 'Intro')
    self._write('appendix.tex', 'Appendix')
    self._run()
    self.assertTrue(self._kept('intro.tex'))
    self.assertTrue(self._kept('appendix.tex'))

  def test_root_tex_referenced_only_from_removed_file_is_removed(self):
    self._write('main.tex', _MAIN % 'Hello')
    self._write('notes.tex', '\\input{scratch}')
    self._write('scratch.tex', 'Scratch')
    self._run()
    self.assertFalse(self._kept('notes.tex'))
    self.assertFalse(self._kept('scratch.tex'))

  def test_second_standalone_document_is_kept(self):
    self._write('main.tex', _MAIN % 'Main')
    self._write('supplement.tex', _MAIN % 'Supplement')
    self._run()
    self.assertTrue(self._kept('main.tex'))
    self.assertTrue(self._kept('supplement.tex'))

  def test_commented_template_next_to_used_package_is_removed(self):
    # Conference kits ship a sample .tex next to the .sty of the same name.
    self._write(
        'main.tex',
        '\\documentclass{article}\n\\usepackage[final]{neurips_2026}\n'
        '\\bibliographystyle{plainnat}\n'
        '\\begin{document}\nHello\n\\end{document}\n',
    )
    self._write('neurips_2026.sty', '\\ProvidesPackage{neurips_2026}\n')
    self._write(
        'neurips_2026.tex', '% \\documentclass{article}\n% Sample text.\n'
    )
    self._write('plainnat.tex', 'Not a bibliography style.')
    self._run()
    self.assertTrue(self._kept('neurips_2026.sty'))
    self.assertFalse(self._kept('neurips_2026.tex'))
    self.assertFalse(self._kept('plainnat.tex'))

  def test_main_with_documentclass_in_input_header_is_kept(self):
    self._write('header.tex', '\\documentclass{article}\n')
    self._write(
        'main.tex', '\\input{header}\n\\begin{document}\nHi\n\\end{document}\n'
    )
    self._write('notes.tex', 'Private notes.')
    self._run()
    self.assertTrue(self._kept('main.tex'))
    self.assertTrue(self._kept('header.tex'))
    self.assertFalse(self._kept('notes.tex'))

  def test_merge_tex_files_skips_dropped_root_files(self):
    self._write('main.tex', _MAIN % '\\input{intro}')
    self._write('intro.tex', 'Intro text')
    self._write('notes.tex', '\\input{scratch}')
    self._write('scratch.tex', 'Scratch')
    merged = []
    original = tex_cleaning._merge_tex_files

    def spy(filename, *args, **kwargs):
      merged.append(filename)
      return original(filename, *args, **kwargs)

    with mock.patch.object(arxiv_latex_cleaner, '_merge_tex_files', spy):
      self._run('--merge_tex_files')
    self.assertEqual(merged, ['main.tex'])
    self.assertIn('Intro text', (self.output / 'main.tex').read_text())
    for name in ('notes.tex', 'scratch.tex', 'intro.tex'):
      self.assertFalse(self._kept(name), name)

  def test_merge_keeps_endinput_file_and_its_shared_dependency(self):
    for command in ('input', 'include'):
      with self.subTest(command=command):
        self._write(
            'main.tex',
            _MAIN % (
                f'Before the child.\n\\{command}{{section}}\n'
                'After the child.\n\\input{parts/shared}'
            ),
        )
        self._write(
            'section.tex',
            'Included section.\n\\input{parts/shared}\n\\endinput\n'
            'Ignored tail.\n',
        )
        self._write('parts/shared.tex', 'Shared text.\n')

        self._run('--merge_tex_files')

        main = (self.output / 'main.tex').read_text(encoding='utf-8')
        self.assertIn(f'\\{command}{{section}}', main)
        self.assertIn('After the child.', main)
        self.assertIn('Shared text.', main)
        self.assertNotIn(r'\endinput', main)
        section = (self.output / 'section.tex').read_text(encoding='utf-8')
        self.assertIn(r'\input{parts/shared}', section)
        self.assertIn(r'\endinput', section)
        self.assertTrue(self._kept('parts/shared.tex'))

  def test_all_root_tex_kept_when_none_declares_documentclass(self):
    self._write('paper.tex', 'Plain TeX\n\\bye\n')
    self._write('other.tex', 'Other plain TeX\n\\bye\n')
    self._run()
    self.assertTrue(self._kept('paper.tex'))
    self.assertTrue(self._kept('other.tex'))


if __name__ == '__main__':
  unittest.main()
