import { expect, it } from 'vitest'

import { makePosition } from '@/domains/portfolio/shared/mocks/position.mock'

import { shouldShowPositionQuantity } from './shouldShowPositionQuantity'

it('shows fractional commodity units and hides cash quantities', () => {
  const metal = makePosition({
    account_category: 'commodities',
    quantity: 0.125678,
    isin: '',
  })
  expect(shouldShowPositionQuantity(metal)).toBe(true)
  expect(shouldShowPositionQuantity({ ...metal, quantity: null })).toBe(false)
  expect(
    shouldShowPositionQuantity(makePosition({ account_category: 'checking' })),
  ).toBe(false)
})
