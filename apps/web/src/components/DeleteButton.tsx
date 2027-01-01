import { useMutation } from '@tanstack/react-query'
import { Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Button } from './Controls'

/** Asks once more before deleting. */
export function DeleteButton({
  onDelete,
  onDeleted,
}: {
  onDelete: () => Promise<void>
  onDeleted: () => Promise<void>
}) {
  const [isSure, setIsSure] = useState(false)
  const remove = useMutation({ mutationFn: onDelete, onSuccess: onDeleted })
  return (
    <Button
      disabled={remove.isPending}
      onBlur={() => {
        setIsSure(false)
      }}
      onClick={(event) => {
        // The second half of a double click is not an answer.
        if (event.detail > 1) return
        if (isSure) remove.mutate()
        else setIsSure(true)
      }}
    >
      <Trash2 className="size-4" aria-hidden="true" />
      {remove.error?.message ?? (isSure ? 'Delete for good' : 'Delete')}
    </Button>
  )
}
