import { reactive, shallowRef } from "vue";
import type { Status, Catalog } from "./contracts";
import { translate, message, type Key } from "./text";

interface Client {
  read<T>(method: string, params?: unknown, options?: {shared?: boolean; refresh?: boolean}): Promise<T>;
  updateInstance(values: {version: string}, mode: "update", options: {confirm: boolean}): Promise<unknown>;
}

export function manager(client: Client) {
  let generation = 0;
  // The host signals task completion separately from accepting an update.
  const page = reactive({
    locale: "en",
    compact: false,
    loading: true,
    busy: false,
    error: "",
    actionError: "",
    taskRunning: false,
    status: shallowRef<Status | null>(null),
    catalog: shallowRef<Catalog | null>(null),
    t: (key: Key, value?: string): string => translate(page.locale, key, value),
    async refresh(force = false) {
      const sequence = ++generation;
      page.loading = true;
      page.error = "";
      try {
        // The status and the catalogues are independent of the frame, so the
        // host's snapshot serves them to every section of the instance: a
        // section reopened within the freshness window answers from it
        // instead of probing the runtime and the registries again.
        const state = await client.read<Status>("status", undefined, {
          shared: true,
          refresh: force,
        });
        if (sequence !== generation) return;
        page.status = state;
        const catalog = await client.read<Catalog>(
          "versions",
          { refresh: force },
          { shared: true, refresh: force },
        );
        if (sequence === generation) page.catalog = catalog;
      } catch (error) {
        if (sequence === generation) page.error = message(error);
      } finally {
        if (sequence === generation) page.loading = false;
      }
    },
    disconnect(reason?: string | null) {
      generation++;
      page.loading = false;
      page.error = reason || page.t("unavailable");
    },
    async act(action: () => Promise<void>) {
      if (page.busy) return;
      page.busy = true;
      page.actionError = "";
      try {
        await action();
      } catch (error) {
        page.actionError = message(error);
      } finally {
        page.busy = false;
      }
    },
    change(value: string, automatic = false) {
      const status = page.status;
      if (
        !status ||
        status.running ||
        page.taskRunning ||
        page.error ||
        page.loading
      )
        return;
      const row = page.catalog?.rows.find((r) => r.version === value);
      if (!row || row.disabled || value === status.installed) return;
      if (
        automatic &&
        (!page.catalog?.hasUpdate || page.catalog.latest !== value)
      )
        return;
      return page.act(async () => {
        page.taskRunning = true;
        try {
          await client.updateInstance({ version: value }, "update", {
            confirm: false,
          });
        } catch (cause) {
          page.taskRunning = false;
          throw cause;
        }
      });
    },
  });
  return page;
}
export type Page = ReturnType<typeof manager>;
