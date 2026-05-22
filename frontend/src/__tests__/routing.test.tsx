/**
 * Block 6.8 — routing smoke test.
 * Spec ref: PHASE_0_TASKS Block 6.8, Architecture §3.1.
 */
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import App from '../App';

describe('routing', () => {
  it('renders UploadPage at /upload', () => {
    render(
      <MemoryRouter initialEntries={['/upload']}>
        <App />
      </MemoryRouter>,
    );
    expect(screen.getByRole('heading', { name: /upload/i })).toBeInTheDocument();
  });

  it('renders CommentPage at /comment', () => {
    render(
      <MemoryRouter initialEntries={['/comment']}>
        <App />
      </MemoryRouter>,
    );
    expect(screen.getByRole('heading', { name: /comment/i })).toBeInTheDocument();
  });

  it('renders a fallback for unknown routes', () => {
    render(
      <MemoryRouter initialEntries={['/nope']}>
        <App />
      </MemoryRouter>,
    );
    expect(screen.getByText(/upload/i)).toBeInTheDocument();
    expect(screen.getByText(/comment/i)).toBeInTheDocument();
  });
});
