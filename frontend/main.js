const { app, BrowserWindow } = require('electron');
const { createSetupWindow, createOverlayWindow, createControlWindow } = require('./src/windows');
const { registerAllHandlers } = require('./src/ipc');
const state = require('./src/state');

// Hot reload in development (renderer files only - no main process restart)
if (process.env.NODE_ENV === 'development') {
  require('electron-reload')(__dirname, {
    // Only watch renderer files, not main.js or preload.js
    ignored: /main\.js|preload\.js|node_modules|[\/\\]\./
  });
}

// Test mode: set to true to skip setup and open overlay directly without WebSocket
const TEST_MODE = process.env.TEST_MODE === 'true';

// Register all IPC handlers
registerAllHandlers();


// App lifecycle
app.whenReady().then(() => {
  if (TEST_MODE) {
    // Test mode: open overlay and control directly, no WebSocket
    createOverlayWindow();
    createControlWindow();
    state.windows.overlay.webContents.once('dom-ready', () => {
      state.windows.overlay.webContents.send('test-mode');
    });
  } else {
    createSetupWindow();
  }

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      if (TEST_MODE) {
        createOverlayWindow();
        createControlWindow();
        state.windows.overlay.webContents.once('dom-ready', () => {
          state.windows.overlay.webContents.send('test-mode');
        });
      } else {
        createSetupWindow();
      }
    }
  });
});

app.on('window-all-closed', () => {
  app.quit();
});

app.on('before-quit', () => {
  state.cleanup();
});

app.on('will-quit', () => {
  state.cleanup();
});
