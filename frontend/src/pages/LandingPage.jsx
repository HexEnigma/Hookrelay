import { Link } from 'react-router-dom'

const STEPS = [
  ['1. Capture', 'Every endpoint gets a unique URL. Incoming events are verified and stored before we answer the sender.'],
  ['2. Deliver', 'HookRelay forwards each event to your app and retries failures with backoff, recording every attempt.'],
  ['3. Diagnose', 'When delivery fails you get a plain-English explanation of the likely cause and one-click replay.'],
]

const TRACE = [
  ['202', 'POST  /hooks/Qx9f.../', 'accepted'],
  ['--', 'github/push  refs/heads/main', ''],
  ['->', 'delivering to my-shop.example/webhooks', ''],
  ['<-', '503 Service Unavailable', ''],
  ['..', 'retry scheduled with backoff', ''],
  ['<-', '200 OK', ''],
  ['ok', 'delivered', ''],
]

export default function LandingPage() {
  return (
    <div className='mx-auto max-w-6xl px-4'>
      <header className='flex items-center justify-between py-6'>
        <span className='font-mono text-lg font-semibold text-accent'>HookRelay</span>
        <nav aria-label='Account' className='flex items-center gap-4 text-sm'>
          <Link to='/login' className='text-muted hover:text-fg'>Log in</Link>
          <Link to='/register' className='rounded-lg bg-accent px-4 py-2 font-medium text-bg transition-colors hover:bg-[#29c4b3]'>Get started</Link>
        </nav>
      </header>

      <main>
        <section className='grid items-center gap-10 py-16 md:grid-cols-2 md:py-24'>
          <div>
            <p className='mb-4 inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1 text-xs text-muted'>
              <span className='h-1.5 w-1.5 rounded-full bg-accent'></span>
              Webhook delivery, with receipts.
            </p>
            <h1 className='max-w-xl text-4xl font-semibold leading-tight md:text-5xl'>
              Never lose a <span className='text-accent'>webhook</span> again.
            </h1>
            <p className='mt-5 max-w-xl text-muted'>
              HookRelay catches events from GitHub and other services, delivers them to your app with automatic retries, and explains failures with AI.
            </p>
            <div className='mt-8 flex flex-wrap gap-3'>
              <Link to='/register' className='rounded-lg bg-accent px-5 py-3 font-medium text-bg transition-colors hover:bg-[#29c4b3]'>Create a free account</Link>
              <a href='#how' className='rounded-lg border border-line bg-surface px-5 py-3 font-medium text-fg transition-colors hover:border-[#2f3d51]'>See how it works</a>
            </div>
          </div>

          <div aria-label='Example delivery trace' className='rounded-xl border border-line bg-surface shadow-2xl shadow-black/40'>
            <div className='flex items-center justify-between border-b border-line px-4 py-3'>
              <div className='flex gap-1.5'>
                <span className='h-2.5 w-2.5 rounded-full bg-danger/60'></span>
                <span className='h-2.5 w-2.5 rounded-full bg-warning/60'></span>
                <span className='h-2.5 w-2.5 rounded-full bg-success/60'></span>
              </div>
              <span className='font-mono text-xs text-muted'>delivery trace ? example</span>
            </div>
            <div className='space-y-1.5 p-4 font-mono text-xs'>
              {TRACE.map(([code, text, note], index) => (
                <div key={index} className='flex gap-3'>
                  <span className={
                    'w-6 shrink-0 ' +
                    (code === 'ok' ? 'text-success' : code === '<-' ? 'text-danger' : code === '202' ? 'text-accent' : 'text-muted')
                  }>{code}</span>
                  <span className={code === 'ok' ? 'text-success' : 'text-fg/90'}>{text}</span>
                  {note && <span className='text-muted'>{note}</span>}
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id='how' aria-labelledby='how-title' className='grid gap-4 pb-16 md:grid-cols-3'>
          <h2 id='how-title' className='sr-only'>How it works</h2>
          {STEPS.map(([title, text]) => (
            <div key={title} className='rounded-xl border border-line bg-surface p-6 transition-colors hover:border-[#2f3d51]'>
              <h3 className='font-semibold text-accent'>{title}</h3>
              <p className='mt-2 text-sm text-muted'>{text}</p>
            </div>
          ))}
        </section>

        <section aria-labelledby='honest' className='pb-24'>
          <h2 id='honest' className='text-xl font-semibold'>What to expect</h2>
          <ul className='mt-3 max-w-2xl list-disc space-y-1 pl-5 text-sm text-muted'>
            <li>Events are stored durably before the sender gets a success response.</li>
            <li>Delivery is at-least-once: your app may receive an event more than once, so use the event id to de-duplicate.</li>
            <li>Ordering is not guaranteed, and AI diagnoses are hypotheses, not facts.</li>
          </ul>
        </section>
      </main>
    </div>
  )
}
