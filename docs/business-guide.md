# HookRelay for Business Owners

A plain-English guide. No code required.

**Live site:** https://hookrelay-he82.onrender.com

---

## What is HookRelay?

HookRelay is a **mailroom for webhooks**.

A *webhook* is an automatic message one service sends to another the moment something happens ? Pathao when a rider marks a parcel delivered, Stripe when a payment succeeds, GitHub when someone pushes code.

Without HookRelay, that message is a single fragile call to your server. If your server is offline or busy when the message arrives, **it is gone forever and nobody notices**.

With HookRelay, every message lands in a safe inbox first, is delivered to your app with automatic retries, and ? if something keeps failing ? is explained in plain English.

---

## Who this is for

- Small online shops using courier services (Pathao, Steadfast, RedX)
- Freelancers and small teams integrating Stripe, bKash, GitHub, or any service that sends webhooks
- Anyone who has ever said *"the order status is wrong and I don't know why"*

It is **not** for large platforms that send webhooks (like Pathao itself). They already have their own delivery infrastructure.

---

## The 5-minute tour

You need nothing but a browser. All destinations below are built-in demo sinks that HookRelay provides, so you can see the whole flow without writing a single line of code.

### 1. Sign up and create a project

Open the live site, register with an email and password, and create one project ? call it **"My Shop"**. A project is a folder that holds your endpoints and events.

### 2. Create an endpoint (the mailbox)

Inside the project, create an endpoint.

- **Name:** Pathao delivery updates
- **Provider:** Generic
- **Verification mode:** None (for this tour)
- **Destination URL:** `https://hookrelay-he82.onrender.com/demo-sink/ok/`
- **Max attempts:** 3

Save. You now have a **receive URL** (it looks like `https://hookrelay-he82.onrender.com/hooks/<token>/`). This is the address you will one day give to the sender.

### 3. Send a test event

Press **Send test event**. Watch the event appear in the list. Click it. You will see:

- **attempt 1 ? 200 OK ? delivered**

That is the happy path. The event was stored, delivered, and recorded. Nothing lost.

### 4. Watch a retry happen

Create a second endpoint with destination `https://hookrelay-he82.onrender.com/demo-sink/flaky/`.

Send a test event. The demo sink fails the first delivery on purpose, then succeeds. You will see the status go **queued ? retrying ? delivered**, with about a minute between attempts. This is the automatic retry with backoff that would save you if your real server were briefly down.

### 5. See a failure diagnosis

Create a third endpoint pointing at `https://hookrelay-he82.onrender.com/demo-sink/always-fails/`, max attempts **1**.

Send a test event. It fails. Open the failed event and press **Diagnose failure**. HookRelay shows a plain-English explanation: *"The destination returned 503 Service Unavailable ? the server was likely overloaded. The event was not retried because the attempt limit was reached."*

That is the feature no ordinary webhook setup gives you: not just "it failed" ? **why** it failed.

### 6. Replay

On the same failed event, press **Replay**. HookRelay re-sends the exact same event to the destination. If the destination is fixed, the replay succeeds. Every replay is recorded in the audit log.

---

## Wiring it to a real sender

When you are ready to receive real webhooks (Pathao, Stripe, GitHub, etc.):

1. Copy the endpoint's **receive URL** from the endpoint page.
2. Open the sender's webhook settings (for example Pathao's Webhook Integration page) and paste that URL as the **Callback URL**.
3. If the sender gives you a **signing secret**, paste it into HookRelay's endpoint settings so signatures can be verified.
4. Set the **destination URL** to your own server's URL where you actually want the event delivered.

From that moment on, every event the sender fires lands in HookRelay first, is stored, and is delivered to your app with retries.

---

## What HookRelay guarantees (and what it does not)

**It guarantees:**
- Every event you receive is stored before the sender is told "received."
- Temporary failures are retried with increasing delays.
- Every attempt is visible in a timeline.
- Failures are explained in plain English.

**It does not guarantee:**
- **Exactly-once delivery.** Over HTTP this is impossible. A retry can duplicate an event if your server processed it but failed to reply. Every attempt carries the same `X-HookRelay-Event-Id` so your server can de-duplicate.
- **Ordering.** Retries and concurrency can reorder events. Use the event id and timestamps.

---

## On the free plan

The live demo runs on free tiers, which is fine for evaluation and small real use:

- **Idle spin-down:** after 15 minutes with no traffic, the service sleeps. The first request after idle takes about 30?60 seconds to wake. Queued events deliver on wake.
- **Storage:** 1 GB PostgreSQL (Neon free tier), 250 MB Redis (Upstash free tier).
- **Uptime:** the free tier is not a production SLA. For real traffic, upgrade the hosting plan.

---

## One sentence

> "You give HookRelay one address. Every time Pathao, Stripe, or GitHub has news for you, they send it there first. HookRelay saves it, delivers it to your app, retries if your app is down, and tells you in plain English if something keeps failing. You never lose an event again."
