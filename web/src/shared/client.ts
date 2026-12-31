import type { ExtensionApi } from "@hanafubuki/extension-sdk";
import type { Status } from "./contracts";

export const TYPE = "io.github.licyk.kohaku-terrarium:kohaku-terrarium";
interface Snapshot {
  instance: { id: string; configRevision: number };
  install: { type: string; instanceIdentity: string; spec: Record<string, unknown> };
  reinstallAction?: { state: string; reason?: string };
}
interface Operation { instanceId: string; operationId: string; phase: string; error?: string | null }
const ended = (phase: string) => ["completed", "failed", "cancelled"].includes(phase);

export async function rpc<T>(api: ExtensionApi, method: string, payload: Record<string, unknown>): Promise<T> {
  const url = new URL(api.backend.url ?? "");
  if (url.protocol !== "http:" || url.hostname !== "127.0.0.1" || !url.port || url.username || url.password || url.pathname !== "/" || url.search || url.hash)
    throw Error("Invalid KT backend origin");
  const token = api.meta.host?.bridgeToken;
  if (!token) throw Error("Host authentication unavailable");
  const response = await api.backend.fetch("/rpc", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
    body: JSON.stringify({ method, payload }), redirect: "error", cache: "no-store",
  });
  const reply = await response.json() as { result: T; error?: string };
  if (!response.ok || reply.error) throw Error(reply.error ?? "KT backend unavailable");
  return reply.result;
}

export function instanceClient(api: ExtensionApi, instanceId: string, finish: (error?: string) => void) {
  let operation: string | null = null, disposed = false, polling = false;
  const snapshot = async () => {
    const current = await api.tauri.invoke<Snapshot>("get_webui_instance", { instanceId });
    if (current.instance.id !== instanceId || current.install.type !== TYPE || !current.install.instanceIdentity)
      throw Error("KohakuTerrarium instance unavailable");
    return current;
  };
  const running = async () => {
    const launches = await api.tauri.invoke<Operation[]>("list_instance_launches");
    return launches.some(item => item.instanceId === instanceId && !ended(item.phase));
  };
  return {
    async read<T>(method: string, params?: unknown, _options?: unknown): Promise<T> {
      const result = await rpc<T>(api, method, { ...(typeof params === "object" && params ? params : {}), instanceId });
      if (method === "status") {
        const status = result as Status;
        status.running = status.running || await running();
      }
      return result;
    },
    async updateInstance(values: {version: string}, _mode: "update", _options: {confirm: boolean}) {
      const current = await snapshot();
      if (disposed || current.reinstallAction?.state !== "available" || await running())
        throw Error(current.reinstallAction?.reason ?? "Stop the instance before switching versions");
      if (disposed || operation) throw Error("An update is already active");
      const next = await api.tauri.invoke<Operation>("start_instance_reinstall", { request: {
        instanceId, expectedInstanceIdentity: current.install.instanceIdentity,
        expectedConfigRevision: current.instance.configRevision, mode: "update", recreateComponents: [],
        spec: { ...current.install.spec, version: values.version },
      } });
      operation = next.operationId;
      return operation;
    },
    async poll() {
      if (!operation || polling || disposed) return;
      polling = true;
      try {
        const next = await api.tauri.invoke<Operation>("get_instance_install", { operationId: operation });
        if (!disposed && ended(next.phase)) {
          operation = null;
          finish(next.phase === "completed" ? undefined : next.error ?? next.phase);
        }
      } catch {
        // Keep the accepted operation locked until authoritative completion.
      } finally { polling = false; }
    },
    dispose() { disposed = true; },
  };
}
