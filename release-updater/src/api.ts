import { callable } from "@decky/api";

export interface Source {
  id: string;
  repo: string;
  kind: "theme" | "plugin";
  name: string;
  auto: boolean;
  prerelease: boolean;
  error: string | null;
  silent: boolean;
  status: "missing" | "current" | "skipped" | "available";
  current: string | null;
  latest: string;
  url: string;
  backup: string | null;
}

export interface State {
  busy: boolean;
  last_check: number;
  sources: Source[];
}

export interface Notice {
  title: string;
  body: string;
  reload_themes: boolean;
}

export interface Suggestion {
  name: string;
  kind: string;
  repo: string;
}

interface InstallRequest {
  artifact: string;
  name: string;
  version: string;
  hash: string;
  type: number;
}

export interface UpdateResult {
  confirm?: string;
  install?: InstallRequest;
}

export interface UpdateAllResult {
  install: InstallRequest[];
  confirm: string[];
}

export type Result<T = null> = { ok: true; result: T } | { ok: false; error: string };

export const getState = callable<[], State>("get_state");
export const takeNotices = callable<[], Notice[]>("take_notices");
export const getSuggestions = callable<[], Suggestion[]>("get_suggestions");
export const check = callable<[], Result>("check");
export const add = callable<[repo: string], Result<string>>("add");
export const remove = callable<[id: string], Result>("remove");
export const update = callable<[id: string, force: boolean], Result<UpdateResult>>("update");
export const updateAll = callable<[], Result<UpdateAllResult>>("update_all");
export const rollback = callable<[id: string], Result>("rollback");
export const setOption = callable<[id: string, option: "auto" | "prerelease", value: boolean], Result>("set_option");
export const reconcile = callable<[], Result>("reconcile");

// Decky's own backend. @decky/api doesn't cover installing plugins or calling other plugins.
declare const DeckyBackend: {
  call(route: string, ...args: unknown[]): Promise<unknown>;
  addEventListener(event: string, listener: () => void): void;
  removeEventListener(event: string, listener: () => void): void;
};

/** Opens Decky's install prompt. Several plugins share one prompt. */
export const requestInstall = (requests: InstallRequest[]) =>
  requests.length === 1
    ? requests.map((r) =>
        DeckyBackend.call("utilities/install_plugin", r.artifact, r.name, r.version, r.hash, r.type),
      )[0]
    : DeckyBackend.call(
        "utilities/install_plugins",
        requests.map(({ type, ...request }) => ({ ...request, install_type: type })),
      );

export const reloadThemes = () =>
  DeckyBackend.call("loader/call_legacy_plugin_method", "CSS Loader", "reset", {});

export function onInstallFinished(listener: () => void) {
  DeckyBackend.addEventListener("loader/plugin_download_finish", listener);
  return () => DeckyBackend.removeEventListener("loader/plugin_download_finish", listener);
}
