import { defineExtension, type Disposable } from "@hanafubuki/extension-sdk";
import { defineComponent, h } from "vue";
import App from "./app/App.vue";
import Overview from "./Overview.vue";
import Settings from "./Settings.vue";
import { TYPE } from "./shared/client";
import { hostComponent } from "./shared/nativeUi";
import "./app/style.css";

export default defineExtension({
  activate(api) {
    const Versions = defineComponent({ inheritAttrs: false, props: { instanceId: String },
      setup: props => () => props.instanceId ? h(App, { api, instanceId: props.instanceId, key: props.instanceId }) : null });
    const InstanceOverview = defineComponent({ inheritAttrs: false, props: { instanceId: String },
      setup: props => () => props.instanceId ? h(Overview, { api, instanceId: props.instanceId, key: props.instanceId }) : null });
    const Preferences = defineComponent({ inheritAttrs: false, setup: () => () => h(Settings, { api }) });
    let slots: Disposable[] = [], last = "";
    function register() {
      const lang = document.documentElement.lang.startsWith("zh") ? "zh" : "en";
      if (last === lang) return;
      last = lang; slots.forEach(slot => slot.dispose());
      slots = [
        api.contribute.slot({id:"overview",slot:"management:overview",types:[TYPE],component:InstanceOverview}),
        api.contribute.slot({id:"versions",slot:"management:sections",types:[TYPE],title:lang==="zh"?"版本":"Versions",group:"basics",order:30,icon:hostComponent("lucide","History"),component:Versions}),
        api.contribute.slot({id:"settings",slot:"settings:sections",title:"KohakuTerrarium",order:10,icon:hostComponent("lucide","Settings2"),component:Preferences}),
      ];
    }
    register();
    const observer = new MutationObserver(register);
    observer.observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});
    api.onDispose(()=>{observer.disconnect();slots.forEach(slot=>slot.dispose());});
  },
});
