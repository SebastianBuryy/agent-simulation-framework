# What we learned while testing

Findings that the code alone does not explain. Add to this when a test with a real model surprises us.

## Small local models

- **They take the easy way out.** When the judge was allowed to answer null for the agreed raise, `gemma4:e4b-it-qat` did so even when a raise was plainly agreed, and accuracy on the labelled cases fell from 22 of 22 to 13. Making the figure required, with 0 percent for no raise, brought it back. Do not offer null in a schema unless code can tell a wrong null from a right one.
- **They get percentages wrong.** £77,600 on £70,000 was reported as 11.71 percent. It is 10.86. Ask for the figure as it was said and calculate in code (`percent_above`).
- **They report open offers as deals.** The judge must cite the acceptance, and code checks the citation. See section 8.3 of the v1 design.
- **They do not read schema descriptions.** Ollama uses the schema only to constrain the reply. Rewriting the field descriptions of the draft form changed nothing until they were also put in the prompt (`builder/form.py`, `field_guide`).
- **They fill forms well and design structures badly.** Ask for the parts that need imagination and assemble the rest in code, as the scenario builder does.
- **"You" confuses them when several people are involved.** Asked to write to each person as "you", the model gave the other side the user's own goal. Use names.
- **They fill fields in order.** Put the evidence before the verdict in a schema.
- **Judge prompts need labelled cases.** Every judge change must be run against `packages/engine/tests/data/judge_cases.json` with `uv run pytest -m ollama`. Unit tests passed on the version that scored 13 of 22. The prompt was tuned on these same cases, so 22 of 22 is not an estimate of accuracy on new conversations. New failures should be added as cases.

## Reading the results

- Eight tries per approach is too few to separate approaches. In the 32-run salary simulation the best two were 4 of 8 and 3 of 8, with intervals of 22 to 78 and 14 to 69 percent.
- The local model is agreeable. Templates need a stated limit and a stated way to change someone's mind, or the results bunch at 0 or 100 percent. The investor pitch was rewritten for this reason.
- Saved simulations keep the scores they were given. Judge fixes do not change them, so older simulations can disagree with newer ones.

## Web app

- Charts of who did the talking and of when a conversation was decided were tried and removed. Neither told the approaches apart.
- Three designs exist. Only the third is developed. The others are frozen builds of the tags `design-1-poster.1` and `design-2-dashboard`, started with `convosim-web --design 1` or `2`. They use the live API, so removing or renaming an API field breaks them.
- Mona Sans draws tabular digits in a monospaced style, so `tabular-nums` is not used.
