## Forms for GitHub issues (2026-12-27)

The owner asked for issue templates. GitHub Issues are on again.

- **ISS-1. The guides send readers to the issue forms.** This replaces
  NAV-5. The support page, the contributing guide and the troubleshooting
  page link to the page that shows all the forms.
- **ISS-2. Forms, not Markdown templates.** A form shows which fields are
  necessary, and a beginner does not have to edit a text with headings.
  There is one form each for a problem, a wrong result, an idea, a guide
  and help with a mission.
- **ISS-3. No empty issue.** The page "New issue" offers the forms, the
  private security report, the troubleshooting page and Basilisk's
  discussions. Thus a report has the version and the steps.
- **ISS-4. Basilisk's two templates are removed.** They ask for Basilisk
  modules, and this fork takes no Basilisk problems.
  `tests/test_issue_forms.py` fails if they come back with a merge.
- **ISS-5. The forms are about this app, not about any program.** The
  owner did not want GitHub's default templates. A wrong number has its
  own form, because the app exists to give right numbers. It asks for the
  value, the expected value with its source, and the calculation that the
  app exports. A test compares the areas and the groups of templates in
  the forms with the ones in the app. Two labels are new: `wrong result`
  and `mission help`.
