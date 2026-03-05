import { beforeEach, describe, expect, it, vi } from 'vitest';
import { aiApi } from '@/features/ai/api';

describe('aiApi', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('calls chat endpoint with expected payload', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      json: async () => ({ response: 'ok' }),
    } as Response);

    const result = await aiApi.chat('hello');

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/ai/chat',
      expect.objectContaining({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: 'hello' }),
      })
    );
    expect(result).toEqual({ response: 'ok' });
  });

  it('calls rag endpoint with expected payload', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      json: async () => ({ results: [] }),
    } as Response);

    const result = await aiApi.rag('query text');

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/ai/rag',
      expect.objectContaining({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: 'query text' }),
      })
    );
    expect(result).toEqual({ results: [] });
  });

  it('calls history endpoint with GET', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      json: async () => ({ history: [] }),
    } as Response);

    const result = await aiApi.getHistory();

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/ai/history');
    expect(result).toEqual({ history: [] });
  });
});
