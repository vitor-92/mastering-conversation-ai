# Content guide

Everything here is data, loaded and validated by `backend/src/conversa/adapters/content_fs.py` against the models in `backend/src/conversa/domain/content.py`. Content must never require a code change.

```
content/<target>/<native>/
├── pair.yaml             language codes and names
├── error-taxonomy.yaml   error categories (a contract: corrector enum, progress, lessons, evals)
├── scenarios/<id>.yaml   role-play situations (fields go into the tutor prompt)
└── lessons/<id>.md       theory, Markdown with YAML front matter
```

- File name = `id`, kebab-case.
- Learner-facing text is in the **native** language. Text the tutor reads as instructions (`ai_role`, `setting`, `opening_line`) is in the **target** language.
- Original writing only: no copied textbook text or copyrighted word lists (the repo is MIT).
- Use the skills: `author-lesson`, `author-scenario`, `add-error-category`, `add-language-pair`.
- After any change: `cd backend && uv run conversa-content validate`, then ask the `pedagogy-reviewer` subagent to review.
