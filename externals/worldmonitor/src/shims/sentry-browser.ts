// Stub for @sentry/browser — no-op shim for local development
export function init(_options: unknown): void {}
export function captureException(_err: unknown, _ctx?: unknown): string { return ''; }
export function captureMessage(_msg: string, _ctx?: unknown): string { return ''; }
export function setUser(_user: unknown): void {}
export function addBreadcrumb(_breadcrumb: unknown): void {}
export function withScope(_callback: (scope: unknown) => void): void {}
export function configureScope(_callback: (scope: unknown) => void): void {}
export const Severity = {};
