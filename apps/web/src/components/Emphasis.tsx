/** Shows the words that a model stressed with stars, as in “I *really* need it”. */
export function Emphasis({ text }: { text: string }) {
  return text
    .split(/\*{1,2}(?=\S)([^*\n]*[^*\s])\*{1,2}/)
    .map((part, index) => (index % 2 ? <em key={index}>{part}</em> : part))
}
