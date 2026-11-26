# HookRelay

HookRelay is a webhook delivery service. When GitHub/Stripe/etc. sends a webhook to your app, HookRelay sits in between: it receives the webhook, stores it durably, forwards it to your real app with automatic retries, and — when delivery fails — explains why with an AI diagnosis. You also get a full history, so you can see every attempt and replay failures.