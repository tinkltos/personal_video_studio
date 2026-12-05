/**
 * Media URL helpers.
 *
 * The backend stores absolute filesystem paths in the database (e.g.
 * ``media/uploads/characters/x.png``) and serves the ``media`` and ``uploads``
 * directories as static mounts. The frontend only knows the HTTP origin, so
 * those paths must be resolved to a URL.
 */

const API_ORIGIN =
  (import.meta.env.VITE_API_ORIGIN as string | undefined) ||
  'http://localhost:8000';

/** Strip the media root prefix so a path becomes mount-relative. */
function normalise(path: string): string {
  // Paths may be absolute (`/Users/.../media/...`) or repo-relative
  // (`media/...`). Only the mount-relative part is meaningful over HTTP.
  const normalised = path.replace(/\\/g, '/');
  const idx = normalised.lastIndexOf('/media/');
  if (idx >= 0) return normalised.slice(idx);
  const uploadsIdx = normalised.lastIndexOf('/uploads/');
  if (uploadsIdx >= 0) return normalised.slice(uploadsIdx);
  if (normalised.startsWith('media/') || normalised.startsWith('uploads/')) {
    return `/${normalised}`;
  }
  return normalised.startsWith('/') ? normalised : `/${normalised}`;
}

/** Full URL for a media file stored at `path`. */
export function mediaUrl(path: string | null | undefined): string {
  if (!path) return '';
  return `${API_ORIGIN}${normalise(path)}`;
}

/** URL for an image preview, falling back to a neutral placeholder. */
export function imageUrl(path: string | null | undefined): string {
  return mediaUrl(path);
}

/** URL for a video file. */
export function videoUrl(path: string | null | undefined): string {
  return mediaUrl(path);
}

export const PLACEHOLDER_IMAGE =
  'data:image/svg+xml;utf8,' +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160">' +
      '<rect width="100%" height="100%" fill="#2a2a2a"/>' +
      '<text x="50%" y="50%" fill="#777" font-family="sans-serif" font-size="14" ' +
      'text-anchor="middle" dominant-baseline="middle">no image</text>' +
      '</svg>'
  );