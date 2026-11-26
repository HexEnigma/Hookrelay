import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { StatusBadge, VerificationBadge } from './StatusBadge'

describe('StatusBadge', () => {
  it.each([
    ['delivered', 'Delivered'],
    ['retrying', 'Retrying'],
    ['pending', 'Queued'],
    ['failed', 'Failed'],
    ['rejected', 'Rejected'],
  ])('shows a text label for %s so colour is never the only signal', (status, label) => {
    render(<StatusBadge status={status} />)
    expect(screen.getByText(label)).toBeInTheDocument()
  })

  it('labels unverified and invalid-signature events', () => {
    render(<><VerificationBadge status='unverified' /><VerificationBadge status='failed' /></>)
    expect(screen.getByText('Unverified')).toBeInTheDocument()
    expect(screen.getByText('Invalid signature')).toBeInTheDocument()
  })
})
