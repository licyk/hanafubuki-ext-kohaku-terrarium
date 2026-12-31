<script setup lang="ts">
import type { ExtensionApi } from "@hanafubuki/extension-sdk";
import { onMounted, onScopeDispose } from "vue";
import { AsyncRegion, InfoBar } from "../shared/nativeUi";
import { instanceClient } from "../shared/client";
import { manager } from "../shared/manager";
import Versions from "../features/versions/Versions.vue";

const props = defineProps<{ api: ExtensionApi; instanceId: string }>();
const client = instanceClient(props.api, props.instanceId, error => {
  page.taskRunning = false;
  if (error) page.actionError = error;
  void page.refresh(true);
});
const page = manager(client);
const locale = () => document.documentElement.lang || "en";
page.locale = locale();
const reload = (force = false) => { if (!page.loading || force) void page.refresh(force); };
let timer: ReturnType<typeof setInterval> | undefined;
let checking = false, disposed = false;
const observer = new MutationObserver(() => {
  if (page.locale !== locale()) { page.locale = locale(); reload(true); }
});
onMounted(() => {
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
  void page.refresh();
  timer = setInterval(() => {
    void client.poll();
    if (checking || page.loading || page.taskRunning || page.busy) return;
    checking = true;
    void client.read<import("../shared/contracts").Status>("status").then(status => {
      if (disposed || page.taskRunning || page.busy) return;
      if (page.status?.installed !== status.installed || page.error) void page.refresh();
      else page.status = status;
    }).catch(() => { if (!disposed) page.disconnect(); }).finally(() => checking = false);
  }, 3000);
});
onScopeDispose(() => { disposed = true; observer.disconnect(); clearInterval(timer); client.dispose(); page.disconnect(); });
</script>
<template>
  <main class="hf-kt-native" :aria-busy="page.loading">
    <AsyncRegion :state="page.status ? 'ready' : page.error ? 'error' : 'loading'" :loading-text="page.t('loading')">
      <template #error><InfoBar severity="error" :message="page.error"><template #action>
        <button type="button" class="btn" @click="reload(true)">{{ page.t("retry") }}</button>
      </template></InfoBar></template>
      <div v-if="page.status" class="stack"><Versions :page="page" /></div>
    </AsyncRegion>
  </main>
</template>
