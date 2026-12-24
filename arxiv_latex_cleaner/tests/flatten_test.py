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
"""Tests for moving the output files to the root folder."""

from pathlib import Path
import tempfile
import unittest

from arxiv_latex_cleaner import __main__ as cleaner_main
from arxiv_latex_cleaner import arxiv_latex_cleaner as cleaner


class FlattenTest(unittest.TestCase):

  def _run(self, body, files, *options, preamble=''):
    """Cleans a project. Returns main.tex and the names of the other files."""
    with tempfile.TemporaryDirectory() as directory:
      root = Path(directory) / 'paper'
      document = (
          '\\documentclass{article}\n' + preamble
          + '\\begin{document}\n' + body + '\n\\end{document}\n'
      )
      for name, content in {'main.tex': document, **files}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(
            content if isinstance(content, bytes) else content.encode()
        )
      cleaner.run_arxiv_cleaner(
          cleaner_main.parse_arguments([str(root), '--flatten', *options])
      )
      output = Path(directory) / 'paper_arXiv'
      self.contents = {
          path.relative_to(output).as_posix(): path.read_bytes()
          for path in output.rglob('*') if path.is_file()
      }
      self.folders = [path for path in output.rglob('*') if path.is_dir()]
      main = self.contents['main.tex'].decode()
      return main, set(self.contents) - {'main.tex'}

  def test_moves_files_and_updates_references(self):
    main, files = self._run(
        '\\input{sections/intro}\n\\include{./sections/end.tex}\n'
        '\\includegraphics[width=\\linewidth, trim={0 0 0 0}]{figures/a/b}\n'
        '\\lstinputlisting{code/run.py}',
        {
            'sections/intro.tex': '\\includegraphics{ figures/my plot.pdf }',
            'sections/end.tex': 'End',
            'figures/a/b.pdf': 'pdf',
            'figures/my plot.pdf': 'pdf',
            'code/run.py': 'pass',
        },
    )
    self.assertEqual(files, {
        'sections_intro.tex', 'sections_end.tex', 'figures_a_b.pdf',
        'figures_my plot.pdf', 'code_run.py',
    })
    self.assertEqual(self.folders, [])
    self.assertIn('\\input{sections_intro}', main)
    self.assertIn('\\include{sections_end.tex}', main)
    self.assertIn('trim={0 0 0 0}]{figures_a_b}', main)
    self.assertIn('\\lstinputlisting{code_run.py}', main)
    self.assertIn(
        b'{ figures_my plot.pdf }', self.contents['sections_intro.tex']
    )

  def test_updates_support_files(self):
    main, files = self._run(
        '\\bibliographystyle{styles/plain}\n\\bibliography{bib/a, bib/b}',
        {
            'styles/plain.bst': 'bst',
            'styles/look.sty': b'\\RequirePackage{styles/base} % \xe9',
            'styles/base.sty': '',
            'bib/a.bib': '',
            'bib/b.bib': '',
        },
        '--keep_bib',
        preamble='\\usepackage{amsmath,styles/look}\n\\usepackage{styles/base}\n',
    )
    self.assertEqual(files, {
        'styles_plain.bst', 'styles_look.sty', 'styles_base.sty',
        'bib_a.bib', 'bib_b.bib',
    })
    self.assertIn('\\usepackage{amsmath,styles_look}', main)
    self.assertIn('\\bibliography{bib_a, bib_b}', main)
    self.assertEqual(
        self.contents['styles_look.sty'],
        b'\\RequirePackage{styles_base} % \xe9',
    )

  def test_graphicspath(self):
    graphicspath = '\\graphicspath{{figures/}{./img/}{other/}}'
    main, files = self._run(
        '\\includegraphics{plot}\\includegraphics{sub/plot}',
        {'figures/plot.pdf': '', 'img/sub/plot.pdf': ''},
        preamble=graphicspath + '\n',
    )
    self.assertEqual(files, {'figures_plot.pdf', 'img_sub_plot.pdf'})
    self.assertIn(graphicspath, main)
    self.assertIn(
        '\\includegraphics{figures_plot}\\includegraphics{img_sub_plot}', main
    )

  def test_ambiguous_graphicspath_stays_in_place(self):
    for body, names in (
        ('\\includegraphics{plot}', {'a/plot.pdf', 'b/plot.pdf'}),
        ('\\includegraphics{plot}\\fig{plot}', {'a/plot.pdf'}),
    ):
      with self.subTest(body=body):
        main, files = self._run(
            body,
            dict.fromkeys(names, ''),
            preamble=(
                '\\graphicspath{{a/}{b/}}\n'
                '\\newcommand{\\fig}[1]{\\includegraphics{#1}}\n'
            ),
        )
        self.assertEqual(files, names)
        self.assertIn(body, main)

  def test_name_collisions_stay_in_place(self):
    names = {'a/b_c.pdf', 'a_b/c.png', 'd/e.pdf', 'd_e.png'}
    body = ''.join('\\includegraphics{%s}' % name for name in sorted(names))
    main, files = self._run(body, dict.fromkeys(names, ''))
    self.assertEqual(files, names)
    self.assertIn(body, main)

  def test_unsupported_references_stay_in_place(self):
    for body, preamble in (
        ('\\fig{figures/plot}', '\\newcommand{\\fig}[1]{\\includegraphics{#1}}'),
        ('\\fig{plot}', '\\newcommand{\\fig}[1]{\\includegraphics{figures/#1}}'),
        ('\\includegraphics{figures/plot}\\includegraphics{\\dir/plot.pdf}', ''),
        ('\\includegraphics{figures/plot}\\input{../figures/plot.pdf}', ''),
        ('\\includegraphics{plot}', ''),
        ('\\includegraphics{figures/plot} \\texttt{figures/plot.pdf}', ''),
        ('\\includegraphics{figures/plot}\\includegraphics{\\x plot}', ''),
    ):
      with self.subTest(body=body):
        main, files = self._run(
            body, {'figures/plot.pdf': ''}, preamble=preamble + '\n'
        )
        self.assertEqual(files, {'figures/plot.pdf'})
        self.assertIn(body, main)

  def test_alternatives_of_one_reference_stay_together(self):
    main, files = self._run(
        '\\includegraphics{figures/plot}\\includegraphics{\\x plot.png}',
        {'figures/plot.pdf': '', 'figures/plot.png': ''},
    )
    self.assertEqual(files, {'figures/plot.pdf', 'figures/plot.png'})
    self.assertIn('\\includegraphics{figures/plot}', main)

  def test_import_packages_keep_folders(self):
    main, files = self._run(
        '\\import{sections/}{intro}\\input{sections/end}',
        {'sections/intro.tex': 'Intro', 'sections/end.tex': 'End'},
    )
    self.assertEqual(files, {'sections/intro.tex', 'sections/end.tex'})
    self.assertIn('\\input{sections/end}', main)

  def test_currfile_keeps_tex_file_names(self):
    main, files = self._run(
        '\\input{sections/intro}\\ref{sec:intro}',
        {
            'sections/intro.tex': (
                '\\label{sec:\\currfilebase}\\includegraphics{figures/plot}'
            ),
            'figures/plot.pdf': '',
        },
    )
    self.assertEqual(files, {'sections/intro.tex', 'figures_plot.pdf'})
    self.assertIn('\\input{sections/intro}', main)

  def test_verbatim_and_ancillary_files(self):
    verbatim = (
        '\\begin{verbatim}\n\\input{figures/x}\n\\end{verbatim}\n'
        '\\verb|\\input{sections/x}|'
    )
    main, files = self._run(
        verbatim + '\\input{sections/intro}',
        {'sections/intro.tex': 'Intro', 'anc/data/a.csv': '1'},
    )
    self.assertEqual(files, {'sections_intro.tex', 'anc/data/a.csv'})
    self.assertIn(verbatim, main)

  def test_eps_conversion_moves_with_its_source(self):
    _, files = self._run(
        '\\includegraphics{figures/plot.eps}',
        {'figures/plot.eps': '', 'figures/plot-eps-converted-to.pdf': ''},
    )
    self.assertEqual(
        files, {'figures_plot.eps', 'figures_plot-eps-converted-to.pdf'}
    )

  def test_merged_tex_files(self):
    main, files = self._run(
        '\\input{sections/intro}',
        {
            'sections/intro.tex': '\\includegraphics{figures/plot}',
            'figures/plot.pdf': '',
        },
        '--merge_tex_files',
    )
    self.assertEqual(files, {'figures_plot.pdf'})
    self.assertIn('\\includegraphics{figures_plot}', main)


if __name__ == '__main__':
  unittest.main()
