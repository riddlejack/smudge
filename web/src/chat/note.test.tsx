import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { expect, test, vi } from 'vitest';
import { Figure } from '../chatkit';

test('a question the tutor wrote says it does not count', async () => {
  (globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
  const box = document.body.appendChild(document.createElement('div')), root = createRoot(box);
  await act(async () => root.render(<Figure spec={{ kind: 'question', question: { stem: 'Which?', choices: [{ id: 'A', text: 'one' }, { id: 'B', text: 'two' }] } }} renderers={{ figures: {}, questionNote: 'Not in your record.' }} />));
  await vi.waitFor(async () => { await act(async () => {}); expect(box.textContent).toContain('Not in your record.'); }, 4000);      // figures load when first drawn
  await act(async () => root.unmount());
});
