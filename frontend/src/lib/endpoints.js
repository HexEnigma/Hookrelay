export const PROVIDER_LABELS = {
  github: 'GitHub',
  stripe: 'Stripe',
  generic: 'Generic (HMAC)',
}

const NONE = ['none', 'None (events are marked unverified)']

// Valid verification modes per provider; these mirror the backend rules.
export const MODE_OPTIONS = {
  github: [['github', 'GitHub signature (X-Hub-Signature-256)'], NONE],
  stripe: [['stripe', 'Stripe signature (Stripe-Signature)'], NONE],
  generic: [['generic_hmac', 'Generic HMAC (X-Signature header)'], NONE],
}

export const needsInboundSecret = (mode) => mode === 'github' || mode === 'stripe'

export function hostOf(url) {
  try {
    return new URL(url).host
  } catch {
    return url
  }
}
