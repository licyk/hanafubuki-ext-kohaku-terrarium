import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

// Share the host Vue runtime with the frame components.
const HOST_MODULES: Record<string, string> = {
  "@hanafubuki/extension-sdk/frame": "../../__hanafubuki/frame.js",
  "@hanafubuki/extension-sdk/ui": "../../__hanafubuki/ui.js",
  vue: "../../__hanafubuki/vue.js",
};

export default defineConfig({
  base: "./",
  plugins: [vue()],
  build: {
    outDir: "../ui/versions",
    emptyOutDir: true,
    modulePreload: false,
    assetsDir: "",
    rollupOptions: {
      input: "index.html",
      external: Object.keys(HOST_MODULES),
      output: {
        paths: HOST_MODULES,
        entryFileNames: "[name].js",
        chunkFileNames: "[name].js",
        assetFileNames: "[name][extname]",
        // A frame may load its own directory only.
        inlineDynamicImports: true,
      },
    },
  },
});
