---
name: author-lesson
description: Write or revise a grammar/theory lesson in content/<target>/<native>/lessons/. Use when the user asks for a new lesson, when an error category in error-taxonomy.yaml points to a lesson that does not exist yet, or when a lesson needs rework after pedagogy review.
---

# Author a lesson

Lessons are the theory half of the product. Each lesson explains one topic to a learner, in the learner's **native language**, and is linked from the error categories the corrector agent emits. When the learner makes an `articles` error, the UI sends them to the lesson whose `categories` include `articles`.

## Before writing

1. Read `content/<target>/<native>/error-taxonomy.yaml`. Find the categories this lesson covers and their `examples`: the lesson must explain those exact mistakes.
2. Read one existing lesson for tone and structure. `content/en/pt-BR/lessons/articles.md` is the reference example.
3. Check that the `id` you plan to use is not taken: `ls content/<target>/<native>/lessons/`.

## File format

Path: `content/<target>/<native>/lessons/<id>.md`. The `id` is kebab-case and equals the file name.

```markdown
---
id: present-simple
title: "Presente simples: rotina, fatos e o -s da terceira pessoa"
level: A1            # CEFR: A1 | A2 | B1 | B2 | C1
categories: [third-person-s]   # taxonomy ids this lesson explains; may be []
summary: Uma frase dizendo o que o aluno vai conseguir fazer depois da lição.
---

## Por que brasileiros erram
## A regra
## Exemplos
## Erros comuns      (table: ❌ Errado | ✅ Certo | Por quê)
## Pratique          (4-6 numbered exercises)
## Respostas         (answers in the same order, with a short reason when useful)
```

Use the section headings above, translated into the native language of the pair. For `pt-BR` they are exactly as written.

## Writing rules

- **Explain the contrast with the native language first.** The value of this product is that it knows *why* a Portuguese speaker makes this mistake. Start from the native-language habit, then show the English rule.
- Explanations in the native language, examples in the target language. Mark target-language words in **bold** or *italics*.
- One topic per lesson. If you need more than ~120 lines, split it into two lessons.
- Examples must be natural, current English. Prefer everyday, work and travel contexts, because those are the scenarios learners practise.
- Never copy text from textbooks or websites. Write original examples. The repo is MIT-licensed and content must be ours.
- No raw HTML. The frontend renders CommonMark + GFM tables only.
- Level honesty: an A1 lesson must not need B1 grammar to understand its own examples.

## After writing

1. If the lesson explains a taxonomy category, make sure that category's `lesson:` field points to this lesson id.
2. Validate: `cd backend && uv run conversa-content validate`. It checks front matter, ids, levels and cross-references.
3. For non-trivial lessons, ask the `pedagogy-reviewer` subagent to review the file before you finish.
