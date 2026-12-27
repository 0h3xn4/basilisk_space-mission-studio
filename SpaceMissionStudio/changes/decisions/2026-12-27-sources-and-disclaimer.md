## Sources page and disclaimer page (2026-12-27)

The owner asked to credit all sources and to disclaim everything, clearly
in the GitHub repository.

- **CRD-1. One page for all sources, `docs/sources.md`.** The licence
  records cover what the package contains. They do not cover ideas, books,
  papers and standards. The new page is a summary with links to the
  records, which stay the authority on licences.
- **CRD-2. One page for all disclaimers, `docs/disclaimer.md`.** It has the
  approved sentences W1 and W2 word for word. The sentences W4 to W6 are
  new, and the owner approved them on 2026-12-27, also for the app
  (`docs/legal/WORDING_DRAFTS.md`).
- **CRD-3. A test keeps the sources page complete.**
  `tests/test_sources_page.py` fails when a data set of
  `packaging/legal/components.json` or a declared library is not on the
  page.
- **CRD-4. The forms warn about the change history.** A project file has
  the user name of its author and can have paths (risk R7). GitHub Issues
  are public.
- **CRD-5. The app has the same disclaimer.** The owner approved W4 to W6
  for the app too. `legal.DISCLAIMER` holds the sentences, and a test
  compares them with the page and with the setup program's text. The About
  window has the sentences on warranty, use and affiliation.
- **CRD-6. One Help command for the two pages.** Help › Disclaimer and
  sources... opens the disclaimer in the Help window, offline. Its first
  lines link to the sources. `scripts/sync_help.py` copies both pages into
  the package.
- **CRD-7. The installers show it.** The Windows setup program has a page
  with the disclaimer after the licence. The text that software centres
  show for the `.deb` has the sentences on affiliation, warranty and use.
