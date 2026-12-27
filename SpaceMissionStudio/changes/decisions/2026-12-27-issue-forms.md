## Forms for GitHub issues (2026-12-27)

The owner asked for issue templates. GitHub Issues are on again.

- **ISS-1. The guides send readers to the issue forms.** This replaces
  NAV-5. The support page, the contributing guide and the troubleshooting
  page link to the page that shows all the forms.
- **ISS-2. Forms, not Markdown templates.** A form shows which fields are
  necessary, and a beginner does not have to edit a text with headings.
  There is one form each for a problem, an idea, a page and a question.
  The four labels are the ones that GitHub gives each repository.
- **ISS-3. No empty issue.** The page "New issue" offers the forms, the
  private security report, the troubleshooting page and Basilisk's
  discussions. Thus a report has the version and the steps.
- **ISS-4. Basilisk's two templates are removed.** They ask for Basilisk
  modules, and this fork takes no Basilisk problems.
  `tests/test_issue_forms.py` fails if they come back with a merge.
