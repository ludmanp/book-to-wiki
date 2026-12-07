# Default templates

Use the project's templates when it has them. These are defaults: copy them into the project's
template folder, translate section titles into the note language, and add domain fields.

## Atomic note
```markdown
---
type: concept            # project's types: concept, technique, procedure, ...
status: draft            # reviewed is set only by a human
aliases: []              # other names of the concept in other books and translations
see_also: []             # the paired note in another section about the same concept
sources:
  - "[[raw/<slug>/<slug>#p<N>]]"
updated: YYYY-MM-DD
---
# <Name as in the main book>

<200-500 words, only from the sources. Gaps: the project's "not described in the source" phrase.>

## Essence
<2-4 sentences.>

## When it applies
<Problems, indications, limits, as the book gives them.>

## Steps
<How it is done or taught.>

## In practice
<What the book shows of its use: examples, dialogues retold, exercises by number.>

## Links
<[[neighbour notes]], [[book hub]], [[paired note]].>
```
The body sections are an example for a methods book. For a test manual they could be: what it
measures, items, scoring, interpretation, psychometrics. For any book, a section with no material
is omitted or says that the source does not describe it.

## Book hub
```markdown
---
type: hub
status: draft
sources:
  - "[[raw/<slug>/<slug>#p<first TOC page>]]"
updated: YYYY-MM-DD
---
# <Short author and title> (<edition year>)

<Full bibliographic line. Source file path. Link to [[raw/<slug>/<slug>]], anchor rule.>

## Contents and coverage
| Chapter | Pages | Notes |
|---|---|---|
| 1. <title> | 19-27 | [[PREFIX-overview]] |
| Preface, bibliography, index | 1-18, 1013-1066 | not compiled: front and back matter |

## Problem pages
<from the extraction report and the compile reports>

## Differences from other books
<numbering, names, content that differs; links to open questions>
```
The hub is written before any subagent starts: the "Notes" column holds the fixed list of names
for the run. Every chapter has a note or "not compiled: <reason>".
