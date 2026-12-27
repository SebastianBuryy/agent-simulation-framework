import { useSuspenseQuery } from '@tanstack/react-query'
import { queries } from '../api/client'
import { chosenOr } from '../lib/providers'
import { useKept } from './useKept'

/** The model to use. Your choice holds for drafting and for running. */
export function useProvider() {
  const { data: providers } = useSuspenseQuery(queries.providers)
  const [chosen, choose] = useKept('model', '')
  return { providers, provider: chosenOr(providers, chosen), choose }
}
