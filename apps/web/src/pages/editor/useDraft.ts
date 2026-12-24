import { useMutation, useQueryClient, useSuspenseQuery } from '@tanstack/react-query'
import { useBlocker } from '@tanstack/react-router'
import { useEffect, useEffectEvent, useState } from 'react'
import { ApiError, queries, saveScenario } from '../../api/client'
import * as sdk from '../../api/generated/sdk.gen'
import type { Hint, Scenario } from '../../api/generated/types.gen'
import { findProblems } from './problems'

const SAVE_AFTER_MS = 700
const RETRY_AFTER_MS = 5000

/** A scenario that saves itself shortly after each change, and before the user leaves. */
export function useDraft(id: string) {
  const client = useQueryClient()
  const { data: saved } = useSuspenseQuery(queries.scenario(id))
  // Only set while there are changes to save. Otherwise the server's version is shown, so that
  // a tab follows what was changed in another one instead of overwriting it.
  const [edited, setEdited] = useState<Scenario>()
  const [problems, setProblems] = useState<Hint[]>([])
  const { mutateAsync, isPending, isError, variables } = useMutation({
    // One at a time, so that an older version never lands on top of a newer one.
    scope: { id: `scenario ${id}` },
    mutationFn: (scenario: Scenario) => saveScenario(id, scenario),
    onSuccess: (next, sent) => {
      client.setQueryData(queries.scenario(id).queryKey, next)
      setEdited((current) => (current === sent ? undefined : current))
      setProblems([])
      void client.invalidateQueries({ queryKey: queries.scenarios.queryKey, exact: true })
      void client.invalidateQueries({ queryKey: ['estimate'] })
    },
    onError: ({ message }) => {
      setProblems([{ field: '', message }])
    },
  })

  /** Saves what is not saved yet. Throws an error that says why if it cannot. */
  const save = async () => {
    if (!edited) return
    const found = findProblems(edited)
    if (found[0]) {
      setProblems(found)
      throw new ApiError(found[0].message)
    }
    await mutateAsync(edited)
  }

  const trySaving = useEffectEvent(() => {
    // The reason is already on the screen.
    save().catch(() => undefined)
  })
  const delay = isError && variables === edited ? RETRY_AFTER_MS : SAVE_AFTER_MS
  useEffect(() => {
    if (!edited || isPending) return
    const timer = setTimeout(trySaving, delay)
    return () => {
      clearTimeout(timer)
    }
  }, [edited, isPending, delay])

  const saveOnHide = useEffectEvent(() => {
    if (document.visibilityState !== 'hidden' || !edited || findProblems(edited).length > 0) return
    // The page may be closing, and this request can outlive it.
    void sdk.saveScenario({ path: { scenario_id: id }, body: { scenario: edited }, keepalive: true })
  })
  useEffect(() => {
    const listener = () => {
      saveOnHide()
    }
    document.addEventListener('visibilitychange', listener)
    return () => {
      document.removeEventListener('visibilitychange', listener)
    }
  }, [])

  useBlocker({
    disabled: !edited,
    enableBeforeUnload: () => problems.length > 0,
    shouldBlockFn: async () => {
      try {
        await save()
        return false
      } catch (error) {
        const reason = error instanceof Error ? error.message : ''
        return !window.confirm(`${reason}\n\nLeave without saving your last changes?`)
      }
    },
  })

  return {
    scenario: edited ?? saved.scenario,
    hints: [...saved.hints, ...problems],
    problem: problems[0]?.message,
    isSaved: !edited,
    save,
    change: (part: Partial<Scenario>) => {
      setEdited((current) => ({ ...(current ?? saved.scenario), ...part }))
    },
  }
}
