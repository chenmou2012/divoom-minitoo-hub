const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("minitooDesktop", {
  isElectron: true,
  platform: process.platform,
});
