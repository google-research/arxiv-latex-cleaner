# How to Contribute

We'd love to accept your patches and contributions to this project. There are
just a few small guidelines you need to follow.

## Contributor License Agreement

Contributions to this project must be accompanied by a Contributor License
Agreement. You (or your employer) retain the copyright to your contribution;
this simply gives us permission to use and redistribute your contributions as
part of the project. Head over to <https://cla.developers.google.com/> to see
your current agreements on file or to sign a new one.

You generally only need to submit a CLA once, so if you've already submitted one
(even if it was for a different project), you probably don't need to do it
again.

## Code reviews

All submissions, including submissions by project members, require review. We
use GitHub pull requests for this purpose. Consult
[GitHub Help](https://help.github.com/articles/about-pull-requests/) for more
information on using pull requests.

## Pull Request Guidelines

This repository is maintained in spare time, so please help keep review load
manageable:

*   **Limit concurrent PRs:** Please keep at most **1–2 open pull requests at a
    time** and wait for review before opening additional ones. Bulk submissions
    may be closed without review.
*   **Focus on real-world issues:** Prefer fixing open, user-reported bugs or
    agreed-upon enhancements over speculative edge-case sweeps that add
    significant complexity for rare inputs. For larger changes or new flags,
    open an issue to discuss scope first.
*   **AI-assisted contributions:** If you use AI tools to write or test a PR,
    please disclose it in the PR description and personally review, understand,
    and verify every line you submit. Automated PR farming is not welcome.
*   **Tests:** Keep changes focused and run the test suite locally before
    submitting:
    ```bash
    python -m unittest discover -s arxiv_latex_cleaner/tests -p "*_test.py" -v
    ```

## Community Guidelines

This project follows
[Google's Open Source Community Guidelines](https://opensource.google.com/conduct/).
