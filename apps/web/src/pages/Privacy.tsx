import type { ReactNode } from 'react'
import { Banner, Page } from '../components/Page'

export function Privacy() {
  return (
    <Page>
      <Banner title="Privacy">
        <p className="mt-5 max-w-[60ch] text-lg leading-snug font-medium">
          What you rehearse is saved on your own computer. We never receive it.
        </p>
      </Banner>
      <div className="mt-10 max-w-[68ch] space-y-9 px-1 leading-relaxed sm:px-10">
        <Part title="The demo website">
          <p>
            The demo only shows saved conversations between made-up people. You can’t enter anything,
            and there are no accounts, cookies, analytics or ads.
          </p>
          <p>
            The website is hosted by Cloudflare. Like any host, it sees your IP address and some
            details about your browser when it sends you a page. Its{' '}
            <Away href="https://www.cloudflare.com/privacypolicy/">privacy policy</Away> says what it
            does with them.
          </p>
        </Part>
        <Part title="The app on your computer">
          <p>
            Your descriptions, scenarios, conversations and reports are saved in a file called{' '}
            <b>convosim.db</b>, in the folder you start the app from. The app sends us nothing, and it
            doesn’t count or track what you do.
          </p>
        </Part>
        <Part title="The model you choose">
          <p>
            With a local model, what you write stays on your computer. A hosted model is different.
            Your description, the people in it and every conversation are sent to the provider you
            chose, under your own account with them, and their privacy policy applies. The menu where
            you choose a model shows which ones are local.
          </p>
          <p>Models with “cloud” in their name run on Ollama’s servers, not on your computer.</p>
        </Part>
        <Part title="Writing about other people">
          <p>
            A hard conversation is usually about somebody else too. You don’t need their real name or
            anything that identifies them, and with a hosted model it is best to leave that out.
          </p>
        </Part>
        <Part title="Deleting it">
          <p>
            Every scenario and every report has a Delete button. Deleting a scenario keeps its
            reports, so delete those as well if you want them gone. To delete everything, close the
            app and delete convosim.db, along with any files next to it whose names start the same
            way. What a provider has received can only be deleted by them.
          </p>
        </Part>
        <Part title="Who is responsible">
          <p>
            convosim is made by Sebastian Bury. For questions about privacy, write to{' '}
            <Away href="mailto:sebastianbury2004@gmail.com">sebastianbury2004@gmail.com</Away>. Last
            changed on 1 January 2027.
          </p>
        </Part>
      </div>
    </Page>
  )
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="text-xl font-bold tracking-tight">{title}</h2>
      <div className="mt-2 space-y-3">{children}</div>
    </section>
  )
}

function Away({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} className="font-medium underline underline-offset-4">
      {children}
    </a>
  )
}
