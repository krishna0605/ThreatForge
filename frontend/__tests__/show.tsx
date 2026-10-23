import { render } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import Notice from '@/components/work/Notice';

// jsdom knows the element, but not how to open it.
HTMLDialogElement.prototype.showModal = function open() { this.open = true; };
HTMLDialogElement.prototype.close = function close() { this.open = false; };

/** Renders a part of the workspace with what its layout normally brings. */
export const show = (page: React.ReactNode) =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      {page}
      <Notice />
    </QueryClientProvider>,
  );
