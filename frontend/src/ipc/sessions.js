const { ipcMain } = require('electron');
const WebSocket = require('ws');
const { loadConfig, saveConfig } = require('../services/config');
const { connectWebSocket } = require('../services/websocket');
const { createOverlayWindow, createControlWindow, createSetupWindow } = require('../windows');
const state = require('../state');

const registerSessionsHandlers = () => {
  // Start interview - connect WebSocket and show overlay
  ipcMain.handle('start-interview', (_event, { deviceId }) => {
    console.log('start-interview called with deviceId:', deviceId);

    if (!state.sessionData?.websocketUrl) {
      console.log('No WebSocket URL available');
      return { error: 'No WebSocket URL available' };
    }

    // Save device selection
    const config = loadConfig();
    config.selectedDeviceId = deviceId;
    saveConfig(config);

    // Close analysis window
    if (state.windows.analysis) {
      state.windows.analysis.close();
    }

    // Create overlay, control window, and connect WebSocket
    createOverlayWindow();
    createControlWindow();
    connectWebSocket(state.sessionData.websocketUrl, state.sessionData.jwtToken);

    // Start audio capture after overlay is ready
    state.windows.overlay.webContents.once('dom-ready', () => {
      console.log('Overlay DOM ready, sending start-audio-capture with deviceId:', deviceId);
      state.windows.overlay.webContents.send('start-audio-capture', { deviceId });
    });

    return { success: true };
  });

  // Send audio data through WebSocket
  ipcMain.on('send-audio', (_event, audioData) => {
    if (state.ws && state.ws.readyState === WebSocket.OPEN) {
      state.ws.send(Buffer.from(audioData));
      state.audioSendCount++;
      if (state.audioSendCount % 20 === 0) {
        console.log(`Main process sent ${state.audioSendCount} audio chunks to WebSocket`);
      }
    } else {
      if (state.audioSendCount === 0) {
        console.log('WebSocket not ready, state:', state.ws?.readyState);
      }
    }
  });

  // Analyze now - send analyze_now message to trigger immediate analysis
  ipcMain.handle('analyze-now', () => {
    console.log('analyze-now called');

    if (state.ws && state.ws.readyState === WebSocket.OPEN) {
      state.ws.send(JSON.stringify({ type: 'analyze_now' }));
      return { success: true };
    }

    return { error: 'WebSocket not connected' };
  });

  // Stop interview - send finish message, close connection, return to setup
  ipcMain.handle('stop-interview', () => {
    console.log('stop-interview called');

    // Send finish message to WebSocket (server will close the connection)
    if (state.ws && state.ws.readyState === WebSocket.OPEN) {
      state.ws.send(JSON.stringify({ type: 'finish' }));
    }
    state.ws = null;
    state.audioSendCount = 0;

    // Close overlay window
    if (state.windows.overlay && !state.windows.overlay.isDestroyed()) {
      state.windows.overlay.destroy();
    }

    // Return to setup window
    createSetupWindow();

    // Close control window (use destroy since closable: false)
    if (state.windows.control && !state.windows.control.isDestroyed()) {
      state.windows.control.destroy();
    }

    // Clear session data
    state.sessionData = null;

    return { success: true };
  });

  // Window dragging for control window
  ipcMain.on('start-window-drag', () => {
    if (state.windows.control && !state.windows.control.isDestroyed()) {
      const [x, y] = state.windows.control.getPosition();
      state.dragStartPos = { x, y };
    }
  });

  ipcMain.on('move-window', (_event, { deltaX, deltaY }) => {
    if (state.windows.control && !state.windows.control.isDestroyed() && state.dragStartPos) {
      state.windows.control.setPosition(
        Math.round(state.dragStartPos.x + deltaX),
        Math.round(state.dragStartPos.y + deltaY)
      );
    }
  });
};

module.exports = { registerSessionsHandlers };
