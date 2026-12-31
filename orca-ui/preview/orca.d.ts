// protocol.ts adds its requests to Orca's module, whose types only the plugin's folder has: here it needs the module to exist.
declare module 'orca' {
  interface PluginRequests {}
  interface PluginPanelEvents {}
}
