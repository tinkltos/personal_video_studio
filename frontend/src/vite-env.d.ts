/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** API base used by the axios client (defaults to http://localhost:8000/api). */
  readonly VITE_API_URL?: string;
  /** Origin used to build absolute media URLs (defaults to http://localhost:8000). */
  readonly VITE_API_ORIGIN?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}