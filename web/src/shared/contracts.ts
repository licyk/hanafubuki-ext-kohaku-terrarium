export interface Status {
  installed: string | null;
  running: boolean;
}

export interface Catalog {
  latest: string | null;
  hasUpdate: boolean;
  rows: { version: string; preview: boolean; disabled: string }[];
}
