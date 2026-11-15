import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import credit from '../../../mobile/test/fixtures/api/credit.json';
import insights from '../../../mobile/test/fixtures/api/insights.json';
import insightsNeedsConsent from '../../../mobile/test/fixtures/api/insights_needs_consent.json';
import { fakeApi, renderAt, SIGNED_IN, status } from './harness';

/** The first visit loads the page's code, which can take a moment in a cold test run. */
const FIRST_LOAD = { timeout: 5000 };

describe('insights', () => {
  it("shows the month's spending from the API", async () => {
    fakeApi({ ...SIGNED_IN, 'GET /insights': insights });
    renderAt('/app/insights');
    expect(await screen.findByRole('tab', { name: 'Spending', selected: true }, FIRST_LOAD)).toBeInTheDocument();
    expect((await screen.findAllByText('₹92,000', {}, FIRST_LOAD)).length).toBeGreaterThan(0);
  });

  it('asks for the insights consent when the API needs it', async () => {
    fakeApi({ ...SIGNED_IN, 'GET /insights': () => status(403, insightsNeedsConsent) });
    renderAt('/app/insights');
    expect(await screen.findByRole('heading', { name: 'Share your bank data to see insights' }, FIRST_LOAD)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Give consent' })).toHaveAttribute('href', '/app/consents?template=insights');
  });

  it("shows Saathi's credit estimate, not a bureau score", async () => {
    fakeApi({ ...SIGNED_IN, 'GET /credit': credit });
    renderAt('/app/insights?tab=credit');
    expect(await screen.findByRole('heading', { name: "Saathi's credit estimate" }, FIRST_LOAD)).toBeInTheDocument();
    expect(screen.getAllByText(/835/).length).toBeGreaterThan(0);
    expect(screen.getAllByText('Not a bureau score').length).toBeGreaterThan(0);
  });
});
