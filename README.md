# Survey Generator & Form Builder

Survey Generator & Form Builder turns a plain-text list of questions into a complete form or survey and returns it as JSON Schema, SurveyJS JSON and a ready-to-embed HTML form. One call costs **US$0.01** (one form). It is deterministic and runs offline: no AI model, no account and no third-party API key is needed.

## What it does (online form builder, survey maker, form generator)

Write one question per line. Add the question type, answer options, required flag and conditional logic in parentheses at the end of the line. The Actor parses the outline, checks it, and returns:

- `jsonSchema`: a JSON Schema (2020-12) validated with the `jsonschema` library, usable to validate submitted answers.
- `surveyJson`: a SurveyJS-compatible survey definition (single page) including required flags, rating scales and `visibleIf` conditions.
- `html`: a self-contained `<form>` with a small script that shows or hides conditional questions.
- `questions`: the parsed questions in a stable, camelCase structure.

## Input example

```json
{
  "title": "Customer Feedback",
  "description": "Tell us what you think.",
  "outline": "Your name (text, required)\nEmail (email)\nHow satisfied are you? (rating 1-5, required)\nWould you recommend us? (yesno)\nWhy not? (longtext, if q4 = no)",
  "submitLabel": "Submit"
}
```

### Outline syntax

| Part | Meaning |
| --- | --- |
| `Question text` | A line with no parentheses is an optional text question. |
| `(text)`, `(longtext)`, `(email)`, `(number)`, `(date)`, `(url)` | Input type. |
| `(yesno)` | Yes / No radio buttons. |
| `(rating 1-5)` | Rating scale, 1-2 up to 1-10 (default 1-5). |
| `(choice: A \| B \| C)` | Single choice. Also `multichoice` (checkboxes) and `dropdown`. Separate options with the pipe character. |
| `, required` | Makes the question mandatory. |
| `, if q1 = Yes` | Show only when an earlier question has that answer. `!=` also works. Questions are numbered q1, q2, ... in order, ignoring blank lines. |

Leading bullets or numbers (`-`, `*`, `1.`, `2)`) are ignored.

## Output example

```json
{
  "status": "ok",
  "title": "Customer Feedback",
  "questionCount": 5,
  "requiredCount": 2,
  "questions": [{"id": "q1", "label": "Your name", "type": "text", "required": true, "options": [], "ratingMax": null, "showIf": null}],
  "jsonSchema": {"type": "object", "properties": {"q1": {"title": "Your name", "type": "string"}}, "required": ["q1", "q3"]},
  "surveyJson": {"title": "Customer Feedback", "pages": [{"name": "page1", "elements": []}]},
  "html": "<form id='generated-form' method='post'>...</form>"
}
```

Every row has a `status` field (`ok` on success). Invalid input (for example an unknown question type or a condition that points to a later question) fails the run with a message naming the line that must be fixed.

## Pricing

US$0.01 per form generated (one call = one form, up to 100 questions).

## Limits

- Up to 100 questions, 20,000 characters of outline, 2,000 characters per line, 50 options per choice question.
- Single-page output. The Actor creates form definitions; it does not host the form or collect responses.
- Option values cannot contain a pipe or a comma; use the pipe only between options.
- HTML checkbox groups (`multichoice`) are not natively enforceable as required in browsers; the required flag is kept in the JSON outputs.
- Not affiliated with Weavely, Typeform or Google Forms. It does not publish to those services.

## For AI agents (MCP)

Call this Actor through Apify's MCP server when a user asks for a form or survey and you already know the questions. One call returns the whole form and costs US$0.01. Copy-paste input:

```json
{"title": "Event RSVP", "outline": "Full name (text, required)\nWill you attend? (yesno, required)\nMeal (choice: Vegetarian | Vegan | Other, if q2 = yes)"}
```

Check `status` is `ok`, then use `html` to embed, `surveyJson` for SurveyJS, or `jsonSchema` to validate answers.

## Credits

JSON Schema generation is checked with [python-jsonschema/jsonschema](https://github.com/python-jsonschema/jsonschema) by Julian Berman, licensed under the MIT License. The SurveyJS output follows the public SurveyJS JSON format (SurveyJS is a separate project and is not bundled).


---
**Hosted version:** [Apify Store](https://apify.com/chun_yung_lo/survey-generator-form-builder) · **Docs:** [https://chunyunglo.github.io/afw-tools/survey-generator-form-builder/](https://chunyunglo.github.io/afw-tools/survey-generator-form-builder/)
