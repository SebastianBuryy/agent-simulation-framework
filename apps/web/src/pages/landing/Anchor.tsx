/**
 * Where a link to a section lands. The router centres what a hash points to, which is wrong for
 * sections taller than the window, so this is a point with a window's height of margin below it.
 */
export function Anchor({ id }: { id: string }) {
  return <span id={id} className="anchor" />
}
