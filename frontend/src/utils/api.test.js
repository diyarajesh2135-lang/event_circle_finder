// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError, tokenStore } from './api';
import { formatDate } from './format';

const respond = (status, body) =>
  Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body) });

describe('api client', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubGlobal('fetch', vi.fn());
  });
  afterEach(() => vi.unstubAllGlobals());

  it('sends JSON and the bearer token', async () => {
    tokenStore.set('abc');
    fetch.mockReturnValue(respond(200, { ok: true }));
    await api('/events', { method: 'POST', body: { a: 1 } });
    const [url, init] = fetch.mock.calls[0];
    expect(url).toBe('/api/events');
    expect(init.method).toBe('POST');
    expect(init.headers).toMatchObject({ 'Content-Type': 'application/json', Authorization: 'Bearer abc' });
    expect(init.body).toBe('{"a":1}');
  });

  it('omits Authorization when signed out', async () => {
    fetch.mockReturnValue(respond(200, []));
    await api('/events');
    expect(fetch.mock.calls[0][1].headers.Authorization).toBeUndefined();
  });

  it('returns null for 204', async () => {
    fetch.mockReturnValue(respond(204));
    expect(await api('/auth/logout', { method: 'POST' })).toBeNull();
  });

  it('turns API errors into readable messages', async () => {
    fetch.mockReturnValueOnce(respond(409, { detail: 'An account with this email already exists' }));
    await expect(api('/auth/register', { method: 'POST', body: {} })).rejects.toMatchObject({
      message: 'An account with this email already exists',
      status: 409,
    });
    fetch.mockReturnValueOnce(respond(422, { detail: [{ loc: ['body', 'email'], msg: 'value is not a valid email address' }] }));
    await expect(api('/auth/register', { method: 'POST', body: {} })).rejects.toThrow('email: value is not a valid email address');
  });

  it('reports an unreachable server', async () => {
    fetch.mockRejectedValue(new TypeError('Failed to fetch'));
    const err = await api('/events').catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(0);
    expect(err.message).toMatch(/Cannot reach the server/);
  });
});

describe('formatDate', () => {
  it('formats ISO dates and tolerates junk', () => {
    expect(formatDate('2027-02-14')).toMatch(/2027/);
    expect(formatDate('not-a-date')).toBe('not-a-date');
  });
});
