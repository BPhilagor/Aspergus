import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as translationApi from '../../api/translation';
import type { DocumentText } from '../../api/types';
import i18n from '../../i18n';
import { DocumentReaderPage } from './DocumentReaderPage';

vi.mock('../../api/translation');

const TEXT: DocumentText = {
  source_language: 'de',
  target_language: 'en',
  needed: true,
  missing: 1,
  failed: 0,
  document_id: 3,
  title: 'Brüche',
  chunks: [{ index: 0, citation: 'doc:3#0', text: 'Ein **Nenner**', translated: false }],
};

describe('DocumentReaderPage', () => {
  beforeEach(async () => {
    vi.resetAllMocks();
    await i18n.changeLanguage('en');
  });

  it('translates the document on first opening and renders its text', async () => {
    vi.mocked(translationApi.fetchDocumentText).mockResolvedValue(TEXT);
    vi.mocked(translationApi.translateDocument).mockResolvedValue({
      ...TEXT,
      missing: 0,
      chunks: [{ index: 0, citation: 'doc:3#0', text: 'A **denominator**', translated: true }],
    });
    render(
      <MemoryRouter initialEntries={['/documents/3']}>
        <Routes>
          <Route path="/documents/:documentId" element={<DocumentReaderPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect((await screen.findByText('denominator')).tagName).toBe('STRONG');
    expect(translationApi.translateDocument).toHaveBeenCalledWith(3);
    expect(screen.getByRole('link', { name: 'Original file' })).toHaveAttribute(
      'href',
      expect.stringContaining('/documents/3/file'),
    );
    expect(
      screen.getByText(/Translated automatically by Apertus from: German/),
    ).toBeInTheDocument();
  });
});
