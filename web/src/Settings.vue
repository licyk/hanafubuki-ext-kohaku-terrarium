<script setup lang="ts">
import type { ExtensionApi } from "@hanafubuki/extension-sdk";
import { computed, onMounted, onScopeDispose, ref } from "vue";
import { InfoBar, PanelHeader, SettingsGroup, SettingsRow, SettingsSwitch } from "./shared/nativeUi";
import { rpc } from "./shared/client";
import en from "../../locales/en.json";
import zh from "../../locales/zh.json";
const props = defineProps<{ api: ExtensionApi }>();
const language = ref(document.documentElement.lang || "en");
const observer = new MutationObserver(() => language.value = document.documentElement.lang || "en");
const chinese = computed(() => language.value.startsWith("zh"));
const text = computed(() => (chinese.value ? zh : en).settings);
const enabled = ref(true), busy = ref(true), failed = ref(false);
let alive = true;
async function load() {
  busy.value = true; failed.value = false;
  try { const values = await props.api.settings.get(); if (alive) enabled.value = values.useInstanceHome !== false; }
  catch { if (alive) failed.value = true; }
  finally { if (alive) busy.value = false; }
}
async function save(value: boolean) {
  if (busy.value) return;
  busy.value = true; failed.value = false;
  try {
    const result = await props.api.settings.patch({ useInstanceHome: value });
    if (alive) enabled.value = result.useInstanceHome !== false;
    await rpc(props.api, "settings.apply", {});
  } catch { if (alive) failed.value = true; }
  finally { if (alive) busy.value = false; }
}
onMounted(() => { observer.observe(document.documentElement, {attributes:true,attributeFilter:["lang"]}); void load(); });
onScopeDispose(() => { alive = false; observer.disconnect(); });
</script>
<template>
  <div class="hf-kt-settings">
    <PanelHeader :title="chinese ? 'KohakuTerrarium 设置' : 'KohakuTerrarium settings'" :description="text.useInstanceHomeHelp" description-as-help />
    <InfoBar v-if="failed" severity="error" :message="chinese ? '无法同步设置，请重试。' : 'Could not synchronize settings. Retry.'">
      <template #action><button type="button" class="btn" @click="load">{{ chinese ? "重试" : "Retry" }}</button></template>
    </InfoBar>
    <SettingsGroup :title="chinese ? '实例隔离' : 'Instance isolation'">
      <SettingsRow :title="text.useInstanceHome" :description="text.useInstanceHomeHelp" control-id="kt-instance-home">
        <SettingsSwitch id="kt-instance-home" :aria-label="text.useInstanceHome" :model-value="enabled" :disabled="busy" @update:model-value="(value: boolean) => save(value)" />
      </SettingsRow>
    </SettingsGroup>
  </div>
</template>
<style scoped>
.hf-kt-settings { display: grid; gap: var(--space-6,24px); padding: var(--space-4,16px); }
</style>
