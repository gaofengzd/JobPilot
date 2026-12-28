import { LibraryError } from './library'

export function logUiLoadFailed(module: string, cause: unknown) {
  console.error('[ui.load_failed]', {
    module,
    status: cause instanceof LibraryError ? cause.status : 'unknown',
    request_id: cause instanceof LibraryError ? cause.requestId : null,
  })
}
