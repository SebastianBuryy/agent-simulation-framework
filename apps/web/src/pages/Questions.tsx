import type { Answered } from '../api/generated/types.gen'

const LONGEST = 1000

/** What the description leaves out, asked one thing at a time. Every answer is optional. */
export function Questions({
  answers,
  onChange,
}: {
  answers: Answered[]
  onChange: (answers: Answered[]) => void
}) {
  return (
    <fieldset className="mt-8">
      <legend className="voice text-2xl">A few questions first</legend>
      <p className="mt-1 text-white/80">
        Answer the ones you can. The draft has to guess the rest, and shows you where it did.
      </p>
      <ol className="mt-5 grid grid-cols-1 gap-x-8 gap-y-5 lg:grid-cols-2">
        {answers.map(({ question, answer }, index) => (
          <li key={question} className="flex flex-col justify-end">
            <label htmlFor={`question-${index}`} className="font-medium">
              {question}
            </label>
            <textarea
              id={`question-${index}`}
              rows={2}
              maxLength={LONGEST}
              value={answer}
              onChange={(event) => {
                onChange(
                  answers.map((other, place) =>
                    place === index ? { question, answer: event.target.value } : other,
                  ),
                )
              }}
              className="field-on-navy mt-2 rounded-lg px-4 py-3"
            />
          </li>
        ))}
      </ol>
    </fieldset>
  )
}
