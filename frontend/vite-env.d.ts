// Types for ImportMetaEnv to fix Property 'env' does not exist on type 'ImportMeta' error
interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
