import { Link } from '@tanstack/react-router'
import { buttonClass } from '../../components/Controls'
import { Card } from '../../components/Surface'
import { REPOSITORY } from '../../lib/demo'

/** Stands in for the run panel in the demo, which has only finished simulations to show. */
export function SavedPanel({ templateId }: { templateId: string }) {
  return (
    <Card title="Already played">
      <p className="leading-relaxed text-muted">
        This demo shows a finished simulation of this conversation. To change the details and run
        your own,{' '}
        <a href={REPOSITORY} className="text-ink underline underline-offset-4">
          get convosim on GitHub
        </a>
        .
      </p>
      <Link
        to="/simulations/$simulationId"
        params={{ simulationId: templateId }}
        className={`${buttonClass('primary')} mt-6 w-full py-3 text-base`}
      >
        Open the report
      </Link>
    </Card>
  )
}
