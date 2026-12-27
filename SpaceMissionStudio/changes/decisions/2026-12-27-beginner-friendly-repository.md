## A repository that is easy for beginners (2026-12-27)

The owner asked to make the repository clearer and simpler to find things
in for newcomers.

- **NAV-1. A test guards the way through the documents.**
  `tests/test_docs_navigation.py` fails on a broken relative link or
  anchor, and on a page that its index does not name. It also fails on a
  wrong number of templates, and on a change to Basilisk's text in the
  root README. CI also runs it for a pull request with documents only.
- **NAV-2. No file moves.** Open pull requests, the PDF editions, the
  help window and links from outside use today's paths. Index pages and
  folder guides give the order. The records in `docs/` stay where they
  are and are the last group of the index.
- **NAV-3. Basilisk's README is folded, not removed.** It is in a
  `<details>` block of the root README. Its text and the link to its
  heading stay the same.
- **NAV-4. The fork's own GitHub pages are in `.github/`.** GitHub shows
  `.github/CONTRIBUTING.md` before the one of the root. Thus the root
  file stays Basilisk's, and contributors to the app get the app's guide.
- **NAV-5. No page sends a reader to GitHub Issues.** They are off by the
  owner's choice (2026-12-16). The guides say so and name the other ways.
  ISS-1 replaces this later on the same day.
- **NAV-6. The front page links straight to the files of a release.** A
  beginner does not have to pick one of eleven files. The record of each
  publication changes these links (`docs/developer/releasing.md`).
